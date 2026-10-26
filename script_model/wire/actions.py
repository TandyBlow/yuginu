# -*- coding: utf-8 -*-
"""wire.actions — step-3 动作族细分：调用点参数事实（只记录、不新增求值）。

按 atom_type 声明维与零起始实参槽（与 v7 对照证据字段同槽位）：
SEND_TO_DECK/sequence=args[2]、BANISH/position=args[1]、
SPECIAL_SUMMON 与 SPECIAL_SUMMON_STEP 的 position=args[6] 与
summon_type=args[1]。三态判据：
- const：根为 ConstRef 且 name 为非空字符串，value 照录原名——不设前缀
  白名单、不归一化拼写（POS_DEFENSE/POS_FACEUP_DEFENCE 等照录），
  SUMMON_VALUE_* 与 SUMMON_TYPE_* 均可照录；
- non_literal：存在实参且根非 ConstRef，保留 ptr——含数字/字符串/布尔/
  nil 的 Lit、Name、BinOp、Call、Invoke；不沿变量绑定、别名、helper
  形参或嵌套常量求值，不拆位运算或折叠表达式；
- missing：实际 args 长度不足（idx>=len(args)），ptr=null；显式 Lit(nil)
  仍为 non_literal。槽内原始 null 不是 missing，属结构损坏。
结构损坏与身份不符均为脚本级错误（不伪装成 missing 或 const）：site 非
`/functions/<fn>/...` 指针、词法 function 与记录不符、指针解析失败、args
非列表、存在实参根不是带非空 node 标签的映射、ConstRef 缺有效 name。
本层结论仅为调用点参数的节点形态和常量原名，不改族身份与旧 sub_type。
"""
from .chains import resolve

DIMENSIONS = {
    "SEND_TO_DECK": (("sequence", 2),),
    "BANISH": (("position", 1),),
    "SPECIAL_SUMMON": (("position", 6), ("summon_type", 1)),
    "SPECIAL_SUMMON_STEP": (("position", 6), ("summon_type", 1)),
}
_FAMILY_API = {atom: api for api, atom in
               (("SendtoDeck", "SEND_TO_DECK"), ("Remove", "BANISH"),
                ("SpecialSummon", "SPECIAL_SUMMON"),
                ("SpecialSummonStep", "SPECIAL_SUMMON_STEP"))}


def identity(script, site, function):
    """记录身份闸（全部行先过，含无维族）：site 须为 functions 下的
    RFC6901 指针且词法 function 与记录一致，解析成功才返回节点。
    无维行不据此推导参数，只保证行身份合法。"""
    if not (isinstance(site, str) and site.startswith("/")):
        raise ValueError(f"record_without_site {function}")
    tokens = site.split("/")
    if len(tokens) < 3 or tokens[1] != "functions" or tokens[2] != function:
        raise ValueError(f"site_function_mismatch {function}")
    return resolve(script, site)


def _duel_api(node, atom_type):
    """校验 site 节点是本族的 Duel.<API> 调用（Call/Invoke 双形态，
    与 sites/treewalk 同口径），返回节点；否则脚本级错误。"""
    api = _FAMILY_API.get(atom_type)
    if isinstance(node, dict) and node.get("node") == "Call":
        callee = node.get("callee") or {}
        ok = (callee.get("node") == "Field"
              and (callee.get("obj") or {}).get("id") == "Duel"
              and callee.get("name") == api)
        method = callee.get("name")
    elif isinstance(node, dict) and node.get("node") == "Invoke":
        ok = ((node.get("obj") or {}).get("id") == "Duel"
              and node.get("method") == api)
        method = node.get("method")
    else:
        raise ValueError(f"site_not_call {atom_type}")
    if not ok:
        raise ValueError(f"site_api_mismatch {atom_type}: {method} != {api}")
    return node


def _arg_state(arg, site, idx, atom_type, name):
    """存在实参的根节点→三态之一：结构损坏即脚本级错误，不降级。"""
    if not (isinstance(arg, dict) and isinstance(arg.get("node"), str)
            and arg["node"]):
        raise ValueError(f"arg_not_node {atom_type}/{name}")
    if arg["node"] == "ConstRef":
        const = arg.get("name")
        if not (isinstance(const, str) and const):
            raise ValueError(f"constref_without_name {atom_type}")
        return {"value": const, "ptr": f"{site}/args/{idx}", "lit": "const"}
    return {"value": None, "ptr": f"{site}/args/{idx}", "lit": "non_literal"}


def dimension_states(script, site, atom_type):
    """单记录参数事实：({维名: {value, ptr, lit}}, {维名: 根节点类型})。
    维键按声明顺序；node kind 供 coverage 的 non_const_nodes 记账。"""
    if not site:
        raise ValueError(f"record_without_site {atom_type}")
    node = _duel_api(resolve(script, site), atom_type)
    args = node.get("args")
    if not isinstance(args, list):
        raise ValueError(f"args_not_list {atom_type}")
    states, kinds = {}, {}
    for name, idx in DIMENSIONS[atom_type]:
        if idx >= len(args):
            states[name] = {"value": None, "ptr": None, "lit": "missing"}
            kinds[name] = None
        else:
            states[name] = _arg_state(args[idx], site, idx, atom_type, name)
            kinds[name] = args[idx]["node"]
    return states, kinds
