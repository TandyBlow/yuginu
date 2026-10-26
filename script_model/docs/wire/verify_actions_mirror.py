"""Step-3 参数事实镜像（零生产导入）——verify_semantics_actions 调用。

独立声明槽位表与三态判据，不 import script_model。判据与生产同契约但
独立实现：存在实参根须为带非空 `node` 标签的映射（V2 节点形态），
ConstRef 另须非空字符串 name；槽内原始 null/标量/无标签映射/无效
ConstRef 均为结构损坏，不得降级成 non_literal 或 missing；missing 仅由
`idx >= len(args)` 决定。行身份闸独立重写（全部行，含无维族）：site 必须
是 `/functions/<段>/...` 指针，函数段按 RFC6901 解码一次后与 function
相符，解析节点须为本族 Duel.<API> 的 Call/Invoke 且 args 为列表。
"""
DIMS = {
    "SEND_TO_DECK": (("sequence", 2),),
    "BANISH": (("position", 1),),
    "SPECIAL_SUMMON": (("position", 6), ("summon_type", 1)),
    "SPECIAL_SUMMON_STEP": (("position", 6), ("summon_type", 1)),
}
API = {"SEND_TO_DECK": "SendtoDeck", "BANISH": "Remove",
       "SPECIAL_SUMMON": "SpecialSummon",
       "SPECIAL_SUMMON_STEP": "SpecialSummonStep",
       "DESTROY": "Destroy", "DRAW": "Draw", "LP_DAMAGE": "Damage",
       "LP_RECOVER": "Recover", "SEARCH": "SendtoHand",
       "SEND_TO_GY": "SendtoGrave", "SEND_TO_HAND": "SendtoHand",
       "SPECIAL_SUMMON_COMPLETE": "SpecialSummonComplete"}


def resolve(doc, pointer):
    node = doc
    for token in pointer.split("/")[1:]:
        token = token.replace("~1", "/").replace("~0", "~")
        node = node[int(token)] if isinstance(node, list) else node[token]
    return node


def _unescape(token):
    """RFC6901 段解码（先 ~1 再 ~0，只解一次，与 resolve 同步）。"""
    return token.replace("~1", "/").replace("~0", "~")


def identity(script, site, function, atom_type=None):
    """行身份（全部行）：指针形态 + 函数段解码后相符 + Duel 调用形态；
    给出 atom_type 时再校验族方法（驱动/核验器一律给出）。"""
    if not (isinstance(site, str) and site.startswith("/")):
        raise ValueError(f"record_without_site {function}")
    tokens = site.split("/")
    if len(tokens) < 3 or tokens[1] != "functions":
        raise ValueError(f"site_function_mismatch {function}")
    if _unescape(tokens[2]) != function:
        raise ValueError(f"site_function_mismatch {function}")
    node = resolve(script, site)
    method = _call_method(node)
    if atom_type is not None and method != API.get(atom_type):
        raise ValueError(
            f"call_shape {atom_type}: {method} != {API.get(atom_type)}")
    if not isinstance(node.get("args"), list):
        raise ValueError(f"args_not_list {atom_type}")
    return node


def _call_method(node):
    """调用形态：Duel 接收者的 Call/Invoke，返回方法名。"""
    if isinstance(node, dict) and node.get("node") == "Call":
        callee = node.get("callee") or {}
        if callee.get("node") == "Field"                 and (callee.get("obj") or {}).get("id") == "Duel":
            return callee.get("name")
    elif isinstance(node, dict) and node.get("node") == "Invoke"             and (node.get("obj") or {}).get("id") == "Duel":
        return node.get("method")
    raise ValueError("call_shape")


def _api_node(script, site, atom_type):
    node = resolve(script, site)
    api = API[atom_type]
    if isinstance(node, dict) and node.get("node") == "Call":
        callee = node.get("callee") or {}
        if callee.get("node") != "Field" \
                or (callee.get("obj") or {}).get("id") != "Duel" \
                or callee.get("name") != api:
            raise ValueError(f"call_shape {atom_type}")
        return node
    if isinstance(node, dict) and node.get("node") == "Invoke" \
            and (node.get("obj") or {}).get("id") == "Duel" \
            and node.get("method") == api:
        return node
    raise ValueError(f"call_shape {atom_type}")


def _state(arg, site, idx, atom_type, name):
    """存在实参→const/non_literal；结构损坏即拒收（不降级）。"""
    if not (isinstance(arg, dict) and isinstance(arg.get("node"), str)
            and arg["node"]):
        raise ValueError(f"arg_not_node {atom_type}/{name}")
    if arg["node"] == "ConstRef":
        const = arg.get("name")
        if not (isinstance(const, str) and const):
            raise ValueError(f"constref_without_name {atom_type}")
        return {"value": const, "ptr": f"{site}/args/{idx}", "lit": "const"}
    return {"value": None, "ptr": f"{site}/args/{idx}", "lit": "non_literal"}


def dimension(script, site, atom_type):
    """镜像三态判据：返回 ({dim: state}, {dim: 根节点类型})。"""
    node = _api_node(script, site, atom_type)
    args = node.get("args")
    if not isinstance(args, list):
        raise ValueError(f"args_not_list {atom_type}")
    states, kinds = {}, {}
    for name, idx in DIMS[atom_type]:
        if idx >= len(args):
            states[name] = {"value": None, "ptr": None, "lit": "missing"}
            kinds[name] = None
        else:
            states[name] = _state(args[idx], site, idx, atom_type, name)
            kinds[name] = args[idx]["node"]
    return states, kinds
