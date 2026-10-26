"""Step-3 参数事实镜像（零生产导入）——verify_semantics_actions 调用。

独立声明槽位表与三态判据，不 import script_model。判据与生产同契约但
独立实现：存在实参根须为带非空 `node` 标签的映射（V2 节点形态），
ConstRef 另须非空字符串 name；槽内原始 null/标量/无标签映射/无效
ConstRef 均为结构损坏，不得降级成 non_literal 或 missing；missing 仅由
`idx >= len(args)` 决定。行身份闸独立重写：site 必须是
`/functions/<fn>/...` 形式指针且词法 function 与记录一致，解析成功。
"""
DIMS = {
    "SEND_TO_DECK": (("sequence", 2),),
    "BANISH": (("position", 1),),
    "SPECIAL_SUMMON": (("position", 6), ("summon_type", 1)),
    "SPECIAL_SUMMON_STEP": (("position", 6), ("summon_type", 1)),
}
API = {"SEND_TO_DECK": "SendtoDeck", "BANISH": "Remove",
       "SPECIAL_SUMMON": "SpecialSummon",
       "SPECIAL_SUMMON_STEP": "SpecialSummonStep"}


def resolve(doc, pointer):
    node = doc
    for token in pointer.split("/")[1:]:
        token = token.replace("~1", "/").replace("~0", "~")
        node = node[int(token)] if isinstance(node, list) else node[token]
    return node


def identity(script, site, function):
    """行身份：site 指针形态 + 词法 function + 可解析；返回解析节点。"""
    if not (isinstance(site, str) and site.startswith("/")):
        raise ValueError(f"record_without_site {function}")
    tokens = site.split("/")
    if len(tokens) < 3 or tokens[1] != "functions" or tokens[2] != function:
        raise ValueError(f"site_function_mismatch {function}")
    return resolve(script, site)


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
