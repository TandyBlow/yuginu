# -*- coding: utf-8 -*-
"""wire.chains — 入口可达、注册边分类、效果锚唯一性、闭包词法标记。

机制分类（S1a 冻结表六类的推广）：
- call：反向 call 可达（context 继承），链逐跳带表达式指针；
- attr_registration：e:Set*(fn) —— 槽位角色取 SLOT_ROLES，效果锚=
  注册方 handler 唯一归属（接收者须为未改写形参），多候选=ambiguous_anchor
  不择优；
- chain_operation_swap：Duel.ChangeChainOperation(ev,fn) —— 只证注册关联，
  运行时被替换链的效果归属不可证；
- aux_factory：aux.* 工厂实参 —— 效果锚=creation 双表示 span 唯一匹配，
  恒为候选（attribution_candidate），无 creation 对应=untracked。
闭包：site 指针途经 FuncLit/LocalFuncDef → closure_lexical（词法定位，
语义归属/阶段 unknown，契约 v2 #2）。深度上界 32、环标记不展开。
"""
from .references import SLOT_ROLES, TOP

DEPTH_CAP = 32
CCO = "Duel.ChangeChainOperation"


def resolve(script, pointer):
    node = script
    for token in pointer.split("/")[1:]:
        token = token.replace("~1", "/").replace("~0", "~")
        node = node[int(token)] if isinstance(node, list) else node[token]
    return node


def stmt_span(script, edge_ptr):
    """边指针最近带 span 的祖先语句（步骤携带 span，表达式无）。"""
    segs = edge_ptr.split("/")
    for end in range(len(segs) - 1, 1, -1):
        try:
            node = resolve(script, "/".join(segs[:end]))
        except (KeyError, IndexError, ValueError, TypeError):
            continue
        if isinstance(node, dict) and "span" in node:
            return node.get("span")
    return None


def closure_lexical(script, site):
    segs = (site or "").split("/")
    for end in range(len(segs) - 1, 1, -1):
        try:
            node = resolve(script, "/".join(segs[:end]))
        except (KeyError, IndexError, ValueError, TypeError):
            continue
        if isinstance(node, dict) and node.get("node") in ("FuncLit",
                                                           "LocalFuncDef"):
            return True
    return False


def reach_entries(fn, edges, handlers):
    """反向 call 可达的 handler 入口：[(entry_fn, effect, role, chain[])]。

    chain=从入口到 fn 的 call 边序列（不含注册边）；深度/环截断标记
    truncated。入口本身是 handler 时 chain 为空。"""
    callers = {}
    for e in edges:
        if e["mechanism"] == "call":
            callers.setdefault(e["dst"], []).append(e)
    found, truncated = [], False
    seen = {fn}

    def dfs(cur, chain):
        nonlocal truncated
        if len(chain) >= DEPTH_CAP:
            truncated = True
            return
        for eff, role in handlers.get(cur, []):
            found.append((cur, eff, role, list(chain)))
        for edge in sorted(callers.get(cur, []),
                           key=lambda e: (e["src"], e["ptr"])):
            if edge["src"] in seen:
                truncated = True  # 环：不展开，留账
                continue
            seen.add(edge["src"])
            dfs(edge["src"], chain + [edge])

    dfs(fn, [])
    return found, truncated


def _creation_anchor(script, edge):
    """aux 工厂边的 creation 双表示效果锚：语句 span 与 effects[i].span
    唯一匹配（span 只用于筛选，多候选=ambiguous_anchor 不择首个）。"""
    span = stmt_span(script, edge["ptr"])
    if span is None:
        return None, "creation_span_missing"
    hits = [i for i, eff in enumerate(script.get("effects") or [])
            if eff.get("span") == span and eff.get("creation") is not None]
    if len(hits) == 1:
        return hits[0], None
    if not hits:
        return None, "aux_created_effect_untracked"
    return None, "ambiguous_anchor"


def classify_registration(script, edge, handlers, params, assigns):
    """注册边（value_arg）分类；返回结论 dict（anchor 缺失时给 why）。"""
    consumer = edge["consumer"]
    src = edge["src"]
    by = sorted(handlers.get(src, []))
    if consumer == CCO:
        return {"mechanism": "chain_operation_swap", "anchor": None,
                "slot_role": None, "by": by, "why": "runtime_replacement_target"}
    if consumer.startswith("invoke:"):
        slot = consumer.split(":", 1)[1]
        slot_role = SLOT_ROLES.get(slot)
        recv = edge.get("receiver")
        if recv is None or recv not in params.get(src, ()) \
                or recv in assigns.get(src, {}):
            return {"mechanism": "attr_registration", "slot": slot,
                    "slot_role": slot_role, "anchor": None, "by": by,
                    "why": "receiver_unresolved"}  # 接收者非未改写形参
        if len(by) == 1:
            return {"mechanism": "attr_registration", "slot": slot,
                    "slot_role": slot_role, "anchor": by[0][0], "by": by,
                    "why": None}
        return {"mechanism": "attr_registration", "slot": slot,
                "slot_role": slot_role, "anchor": None, "by": by,
                "why": "ambiguous_anchor" if by else "anchor_no_handler"}
    if consumer.startswith("aux."):
        anchor, why = _creation_anchor(script, edge)
        return {"mechanism": "aux_factory", "anchor": anchor, "slot_role":
                None, "by": by, "why": why, "candidate": True}
    return {"mechanism": "value_arg", "anchor": None, "slot_role": None,
            "by": by, "why": "unclassified_consumer"}


def registrations(fn, edges, script, handlers, params, assigns):
    """进入 fn 的全部注册边分类结果（证据留账，含未成 entry 的）。"""
    out = []
    for edge in sorted((e for e in edges if e["mechanism"] == "value_arg"
                        and e["dst"] == fn),
                       key=lambda e: (e["src"], e["ptr"])):
        info = classify_registration(script, edge, handlers, params, assigns)
        info.update(src=edge["src"], consumer=edge["consumer"],
                    ptr=edge["ptr"], arg_index=edge["arg_index"])
        out.append(info)
    return out
