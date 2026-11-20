"""Independent attribution-proof validation: every entry justified hop by hop.

零生产导入（绑定/闭包事实层见 verify_semantics_bindings）。逐机制：
- direct：handlers 含 (eff, role)；
- attr_registration：证据指针的宿主 Invoke 槽位∈SLOT_ROLES、实参引用本行
  函数且绑定有效、接收者=注册方首参且未被改写、注册方 handler 唯一
  归属该效果；
- call_chain：证据=hops（fn→origin 序）：每跳为 Call.callee 位且该处
  引用绑定有效（根遮蔽/闭包体内/字段覆写后即红）、hops[0] 引用本行
  函数、相邻跳衔接、origin 入口经 direct/锚定注册证成；
- aux_factory：宿主调用 aux.*、实参引用本行函数且绑定有效、
  effects[eff].creation 与该调用节点深度相等（span 仅筛选）。
锚定注册独立重找：闭包体内/接收者改写/实参绑定失效均不成锚。
"""
import json

from verify_semantics_bindings import (assigned_names, callee_root_unshadowed,
                                       closure_contained, enclosing_function,
                                       reference_valid, resolve, stmt_span)

SLOT_ROLES = {"SetOperation": "operation", "SetCost": "cost",
              "SetCondition": "condition", "SetTarget": "target",
              "SetValue": "value"}
CCO = "Duel.ChangeChainOperation"


def ref_target(node):
    if not isinstance(node, dict):
        return None
    tag = node.get("node")
    if tag == "Field" and (node.get("obj") or {}).get("node") == "Name":
        return node["obj"].get("id", "?") + "." + str(node.get("name"))
    if tag == "Name":
        return node.get("id")
    if tag == "Call":
        callee = node.get("callee") or {}
        obj = callee.get("obj") or {}
        if callee.get("node") == "Field" and obj.get("node") == "Name":
            return obj.get("id", "?") + "." + str(callee.get("name"))
    return None


def _walk(value, ptr=""):
    if isinstance(value, dict):
        yield ptr, value
        for key, child in value.items():
            k = key.replace("~", "~0").replace("/", "~1")
            yield from _walk(child, ptr + "/" + k)
    elif isinstance(value, list):
        for i, child in enumerate(value):
            yield from _walk(child, ptr + "/" + str(i))


def handlers_of(script):
    out = {}
    for i, eff in enumerate(script.get("effects") or []):
        for role, ref in sorted((eff.get("handlers") or {}).items()):
            if isinstance(ref, str) and ref.startswith("fn/"):
                out.setdefault(ref[3:], []).append([i, role])
    return out


def first_param(script, fn):
    fndef = (script.get("functions") or {}).get(fn) or {}
    params = fndef.get("params") or []
    return params[0] if params else None


def anchored_entries(script, fn, handlers=None):
    """独立重找 fn 的锚定注册：(eff, slot_role, ptr) 列表。"""
    handlers = handlers if handlers is not None else handlers_of(script)
    found = []
    for fname, fndef in (script.get("functions") or {}).items():
        for ptr, node in _walk(fndef.get("body") or {},
                               "/functions/" + fname.replace("~", "~0")
                               .replace("/", "~1") + "/body"):
            if node.get("node") != "Invoke" \
                    or node.get("method") not in SLOT_ROLES:
                continue
            args = node.get("args") or []
            if not args or ref_target(args[0]) != fn:
                continue
            if closure_contained(script, ptr):
                continue  # 闭包体内词法定义≠执行
            obj = node.get("obj") or {}
            if obj.get("node") != "Name" or obj.get("id") != first_param(
                    script, fname):
                continue
            if obj.get("id") in assigned_names(script, fname) \
                    or not reference_valid(script, ptr + "/args/0"):
                continue  # 接收者被改写/实参绑定失效：不成锚
            by = handlers.get(fname) or []
            if len(by) == 1:
                found.append((by[0][0], SLOT_ROLES[node.get("method")], ptr))
    return found


def _justify_origin(script, fn, eff, role, handlers):
    if [eff, role] in handlers.get(fn, []):
        return True
    return any(a == eff and r == role
               for a, r, _p in anchored_entries(script, fn, handlers))


def validate_entry(script, row_fn, entry, handlers):
    eff, role = entry["effect_index"], entry["role"]
    evidence = entry["evidence"]
    for mechanism in entry["mechanisms"]:
        if mechanism == "direct":
            assert [eff, role] in handlers.get(row_fn, []), \
                f"direct 须精确来自 handlers {row_fn} {eff}"
        elif mechanism == "attr_registration":
            ptr = evidence[0]
            g = enclosing_function(ptr)
            assert g is not None, f"注册证据不在函数体 {row_fn} {ptr}"
            node = resolve(script, ptr)
            host = resolve(script, ptr.rsplit("/args/", 1)[0])
            recv = (host.get("obj") or {}).get("id")
            assert host.get("node") == "Invoke" \
                and host.get("method") in SLOT_ROLES \
                and ref_target(node) == row_fn \
                and recv == first_param(script, g) \
                and len(handlers.get(g) or []) == 1 \
                and handlers[g][0][0] == eff \
                and role == SLOT_ROLES[host.get("method")], \
                f"注册证据不成锚 {row_fn} {ptr}"
            assert recv not in assigned_names(script, g), \
                f"注册接收者被改写 {row_fn} {ptr}"
            assert reference_valid(script, ptr), \
                f"注册实参绑定失效 {row_fn} {ptr}"
        elif mechanism == "call_chain":
            assert evidence, f"call_chain 缺证据 {row_fn}"
            for ptr in evidence:  # 边类型：必须是 Call 节点的 callee 位
                assert ptr.endswith("/callee"), f"非调用边指针 {row_fn} {ptr}"
                host = resolve(script, ptr[: -len("/callee")])
                assert isinstance(host, dict) and host.get("node") == "Call" \
                    and host.get("callee") is resolve(script, ptr), \
                    f"指针不在 Call.callee 位 {row_fn} {ptr}"
                assert reference_valid(script, ptr), \
                    f"调用边绑定/闭包失效 {row_fn} {ptr}"
            assert ref_target(resolve(script, evidence[0])) == row_fn, \
                f"首跳未指向本行函数 {row_fn}"
            for prev, nxt in zip(evidence, evidence[1:]):
                assert ref_target(resolve(script, nxt)) == \
                    enclosing_function(prev), f"跳间断裂 {row_fn} {nxt}"
            origin = enclosing_function(evidence[-1])
            assert origin is not None, f"top_body 来源不得充当入口 {row_fn}"
            assert _justify_origin(script, origin, eff, role, handlers), \
                f"origin 入口无关联 {row_fn} {origin}"
        elif mechanism == "aux_factory":
            ptr = evidence[0]
            host = resolve(script, ptr.rsplit("/args/", 1)[0])
            api = ref_target(host)
            eff_record = (script.get("effects") or [])[eff]
            assert str(api or "").startswith("aux.") \
                and eff_record.get("span") is not None \
                and stmt_span(script, ptr) == eff_record.get("span") \
                and json.dumps(eff_record.get("creation"), sort_keys=True) \
                == json.dumps(host, sort_keys=True), f"工厂锚不成 {row_fn}"
            assert ref_target(resolve(script, ptr)) == row_fn \
                and reference_valid(script, ptr), \
                f"工厂实参引用/绑定失效 {row_fn} {ptr}"
        else:
            raise AssertionError(f"未知机制 {mechanism}")


def validate_lib_context(lib_script, reg, row_fn, load_card):
    """跨文件语境核验：卡路径存在且指针解析到该 aux 调用的 callee 位；
    库侧入口函数体内确实引用本行函数（两侧任一失真即红）。"""
    card_path = reg["src"].split("#", 1)[0]
    card = load_card(card_path)
    assert card is not None, f"跨文件语境卡缺失 {card_path}"
    node = resolve(card, reg["ptr"])
    if reg["ptr"].endswith("/callee"):  # 普通工厂调用形态
        host_ptr = reg["ptr"][: -len("/callee")]
        host = resolve(card, host_ptr)
        assert isinstance(host, dict) and host.get("node") == "Call" \
            and host.get("callee") is node \
            and ref_target(node) == reg["consumer"] \
            and callee_root_unshadowed(card, host_ptr), \
            f"卡侧语境失真 {card_path}"
    else:  # 函数值实参形态（卡函数传入 aux 入口）
        assert "/args/" in reg["ptr"], f"非调用语境指针 {reg['ptr']}"
        host_ptr = reg["ptr"].rsplit("/args/", 1)[0]
        host = resolve(card, host_ptr)
        callee = (host or {}).get("callee") if isinstance(host, dict) else None
        assert isinstance(host, dict) and host.get("node") == "Call" \
            and ref_target(callee) == reg["consumer"] \
            and callee_root_unshadowed(card, host_ptr), \
            f"卡侧语境失真 {card_path}"
    entry = "Auxiliary." + reg["consumer"].split(".", 1)[1]
    body = (lib_script.get("functions") or {}).get(entry, {}).get("body")
    assert body is not None, f"库入口缺失 {entry}"
    assert any(ref_target(n) == row_fn for _p, n in _walk(body)), \
        f"库侧未引用 {row_fn} @ {entry}"
