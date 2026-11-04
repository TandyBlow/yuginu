# -*- coding: utf-8 -*-
"""wire.chains — 入口可达、注册边分类、效果锚唯一性、闭包词法标记。

入口两类：handlers 直连（direct）；锚定注册（attr_registration——接收者须为
注册方**首参**且未被改写：事件回调 ABI 中效果恒为第一实参，re/eg 等后续
形参不得视作当前效果；槽位角色取 SLOT_ROLES；多候选=ambiguous_anchor 不择
首个）。可达图=call 边 + 锚定注册边（注册后的 operation 再调 helper 沿途
继承入口语境）。creation 锚：span 只作筛选，须 creation 调用节点与工厂调用
节点深度相等才成立。CCO 只证注册关联；aux 工厂恒候选。闭包：site 途经
FuncLit/LocalFuncDef → closure_lexical。深度上界 32、环/截断上浮不静默。
"""
import json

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


def _enclosing_call(script, edge_ptr):
    try:
        return resolve(script, edge_ptr.rsplit("/args/", 1)[0])
    except (KeyError, IndexError, ValueError, TypeError):
        return None


def _creation_anchor(script, edge):
    """aux 工厂效果锚：span 筛选 + creation 调用节点与工厂调用节点深度
    相等（同 span 的无关 CreateEffect 不得成为候选）。"""
    span = stmt_span(script, edge["ptr"])
    call_node = _enclosing_call(script, edge["ptr"])
    if span is None or not isinstance(call_node, dict):
        return None, "creation_span_missing"
    want = json.dumps(call_node, sort_keys=True)
    hits = [i for i, eff in enumerate(script.get("effects") or [])
            if eff.get("span") == span and eff.get("creation") is not None
            and json.dumps(eff["creation"], sort_keys=True) == want]
    if len(hits) == 1:
        return hits[0], None
    if not hits:
        return None, "aux_created_effect_untracked"
    return None, "ambiguous_anchor"


def classify_registration(script, edge, handlers, params, assigns):
    """注册边（value_arg）分类；返回结论 dict（anchor 缺失时给 why）。"""
    consumer, src = edge["consumer"], edge["src"]
    by = sorted(handlers.get(src, []))
    if consumer == CCO:
        return {"mechanism": "chain_operation_swap", "anchor": None,
                "slot_role": None, "by": by,
                "why": "runtime_replacement_target"}
    if consumer.startswith("invoke:"):
        slot = consumer.split(":", 1)[1]
        if slot not in SLOT_ROLES:
            return {"mechanism": "attr_registration", "slot": slot,
                    "slot_role": None, "anchor": None, "by": by,
                    "why": "undeclared_slot"}  # 未声明槽位不算注册
        slot_role = SLOT_ROLES.get(slot)
        recv = edge.get("receiver")
        first_param = params.get(src, [None])[0] if params.get(src) else None
        if recv is None or recv != first_param \
                or recv in assigns.get(src, ()):
            return {"mechanism": "attr_registration", "slot": slot,
                    "slot_role": slot_role, "anchor": None, "by": by,
                    "why": "receiver_unresolved"}
        if len(by) == 1:
            return {"mechanism": "attr_registration", "slot": slot,
                    "slot_role": slot_role, "anchor": by[0][0], "by": by,
                    "why": None}
        return {"mechanism": "attr_registration", "slot": slot,
                "slot_role": slot_role, "anchor": None, "by": by,
                "why": "ambiguous_anchor" if by else "anchor_no_handler"}
    if consumer.startswith("aux."):
        anchor, why = _creation_anchor(script, edge)
        return {"mechanism": "aux_factory", "anchor": anchor,
                "slot_role": None, "by": by, "why": why, "candidate": True}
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


def entry_map(script, edges, handlers, params, assigns):
    """fn → [(效果, 角色, 机制, ptr)]：handlers 直连 + 锚定注册。"""
    out = {}
    for fn, roles in handlers.items():
        out[fn] = [[eff, role, "direct", None]
                   for eff, role in roles]
    for edge in edges:
        if edge["mechanism"] != "value_arg":
            continue
        info = classify_registration(script, edge, handlers, params, assigns)
        if info["mechanism"] == "attr_registration" and info["why"] is None:
            out.setdefault(edge["dst"], []).append(
                [info["anchor"], info["slot_role"], "attr_registration",
                 edge["ptr"]])
    return out


def reach_entries(fn, edges, entries_of):
    """可达入口：[(origin_fn, eff, role, 机制, 链 ptr[])] + truncated。

    图=call 边（反向）+各节点自身入口（handlers/锚定注册）；call 边沿途
    继承入口语境；深度上界 DEPTH_CAP，环与截断上浮不静默。"""
    callers = {}
    for e in edges:
        if e["mechanism"] == "call":
            callers.setdefault(e["dst"], []).append(e)
    found, truncated = [], False
    seen = {fn}

    def emit(node, chain):
        for eff, role, mechanism, ptr in entries_of.get(node, []):
            if node == fn and not chain:
                found.append((node, eff, role, mechanism, [], ptr))
            elif node == fn:
                found.append((node, eff, role, mechanism, list(chain), ptr))
            else:
                found.append((node, eff, role, "call_chain", list(chain),
                              ptr))

    def dfs(cur, chain):
        nonlocal truncated
        emit(cur, chain)
        if len(chain) >= DEPTH_CAP:
            truncated = True
            return
        for edge in sorted(callers.get(cur, []),
                           key=lambda e: (e["src"], e["ptr"])):
            if edge["src"] in seen:
                truncated = True  # 环：留账不展开
                continue
            seen.add(edge["src"])
            dfs(edge["src"], chain + [edge["ptr"]])

    dfs(fn, [])
    return found, truncated
