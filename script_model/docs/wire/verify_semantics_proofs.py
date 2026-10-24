"""Independent attribution-proof validation: every entry justified hop by hop.

零生产导入（SLOT_ROLES/CCO 常量镜像）。逐机制独立验证：
- direct：handlers 含 (eff, role)；
- attr_registration：证据指针的宿主 Invoke 槽位∈SLOT_ROLES、实参引用本行
  函数、接收者=注册方首参、注册方 handler 唯一归属该效果；
- call_chain：证据=hops（fn→origin 序）：hops[0] 引用本行函数、相邻跳
  target(hops[i+1])==enclosing_fn(hops[i])、origin 入口经 direct/锚定注册
  证成——效果号在界内但无关联（5→0 篡改）即红；
- aux_factory：宿主调用 aux.*、effects[eff].creation 与该调用节点深度
  相等（span 仅筛选）。
锚定注册独立重找（不 import 生产分类器）。
"""
import json

SLOT_ROLES = {"SetOperation": "operation", "SetCost": "cost",
              "SetCondition": "condition", "SetTarget": "target",
              "SetValue": "value"}
CCO = "Duel.ChangeChainOperation"


def resolve(doc, pointer):
    node = doc
    for token in pointer.split("/")[1:]:
        token = token.replace("~1", "/").replace("~0", "~")
        node = node[int(token)] if isinstance(node, list) else node[token]
    return node


def enclosing_function(ptr):
    segs = ptr.split("/")
    if len(segs) > 2 and segs[1] == "functions":
        return segs[2].replace("~1", "/").replace("~0", "~")
    return None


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
    """独立重找 fn 的锚定注册：(eff, slot_role) 列表。"""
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
            obj = node.get("obj") or {}
            if obj.get("node") != "Name" or obj.get("id") != first_param(
                    script, fname):
                continue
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
            assert _justify_origin(script, row_fn, eff, role, handlers), \
                f"direct 入口无 handler/锚关联 {row_fn} {eff}"
        elif mechanism == "attr_registration":
            ptr = evidence[0]
            g = enclosing_function(ptr)
            assert g is not None, f"注册证据不在函数体 {row_fn} {ptr}"
            node = resolve(script, ptr)
            host = resolve(script, ptr.rsplit("/args/", 1)[0])
            assert host.get("node") == "Invoke" \
                and host.get("method") in SLOT_ROLES \
                and ref_target(node) == row_fn \
                and (host.get("obj") or {}).get("id") == first_param(script, g) \
                and len(handlers.get(g) or []) == 1 \
                and handlers[g][0][0] == eff \
                and role == SLOT_ROLES[host.get("method")], \
                f"注册证据不成锚 {row_fn} {ptr}"
        elif mechanism == "call_chain":
            assert evidence, f"call_chain 缺证据 {row_fn}"
            for ptr in evidence:  # 边类型：必须是 Call 节点的 callee 位
                assert ptr.endswith("/callee"), f"非调用边指针 {row_fn} {ptr}"
                host = resolve(script, ptr[: -len("/callee")])
                assert isinstance(host, dict) and host.get("node") == "Call" \
                    and host.get("callee") is resolve(script, ptr), \
                    f"指针不在 Call.callee 位 {row_fn} {ptr}"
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
                and _stmt_span(script, ptr) == eff_record.get("span") \
                and json.dumps(eff_record.get("creation"), sort_keys=True) \
                == json.dumps(host, sort_keys=True), f"工厂锚不成 {row_fn}"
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
        host = resolve(card, reg["ptr"][: -len("/callee")])
        assert isinstance(host, dict) and host.get("node") == "Call" \
            and host.get("callee") is node \
            and ref_target(node) == reg["consumer"], \
            f"卡侧语境失真 {card_path}"
    else:  # 函数值实参形态（卡函数传入 aux 入口）
        assert "/args/" in reg["ptr"], f"非调用语境指针 {reg['ptr']}"
        host = resolve(card, reg["ptr"].rsplit("/args/", 1)[0])
        callee = (host or {}).get("callee") if isinstance(host, dict) else None
        assert isinstance(host, dict) and host.get("node") == "Call" \
            and ref_target(callee) == reg["consumer"], \
            f"卡侧语境失真 {card_path}"
    entry = "Auxiliary." + reg["consumer"].split(".", 1)[1]
    body = (lib_script.get("functions") or {}).get(entry, {}).get("body")
    assert body is not None, f"库入口缺失 {entry}"
    assert any(ref_target(n) == row_fn for _p, n in _walk(body)), \
        f"库侧未引用 {row_fn} @ {entry}"


def _stmt_span(script, ptr):
    segs = ptr.split("/")
    for end in range(len(segs) - 1, 1, -1):
        try:
            node = resolve(script, "/".join(segs[:end]))
        except (KeyError, IndexError, ValueError, TypeError):
            continue
        if isinstance(node, dict) and "span" in node:
            return node.get("span")
    return None
