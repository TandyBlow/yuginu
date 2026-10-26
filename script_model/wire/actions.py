# -*- coding: utf-8 -*-
"""wire.actions — step-3 动作族细分：调用点参数事实（只记录、不新增求值）。

按 atom_type 声明维与零起始实参槽（与 v7 对照证据字段同槽位）：
SEND_TO_DECK/sequence=args[2]、BANISH/position=args[1]、
SPECIAL_SUMMON 与 SPECIAL_SUMMON_STEP 的 position=args[6] 与
summon_type=args[1]。判据仅检查实参根节点是否为 ConstRef：
- const：根为 ConstRef 且 name 为非空字符串，value 照录原名——不设前缀
  白名单、不归一化拼写（POS_DEFENSE/POS_FACEUP_DEFENCE 等照录），
  SUMMON_VALUE_* 与 SUMMON_TYPE_* 均可照录；
- non_literal：存在实参且根非 ConstRef，保留 ptr——含数字/字符串/布尔/
  nil 的 Lit、Name、BinOp、Call、Invoke；不沿变量绑定、别名、helper
  形参或嵌套常量求值，不拆位运算或折叠表达式；
- missing：实际 args 长度不足，ptr=null；显式 Lit(nil) 仍为 non_literal。
site 无法解析、调用形态/方法与族不符、args 非列表、ConstRef 缺有效
name 均为脚本级错误（不伪装成 missing 或 const）。本层结论仅为调用点
参数的节点形态和常量原名，不改族身份与旧 sub_type。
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
        arg = args[idx] if idx < len(args) else None
        kinds[name] = arg.get("node") if isinstance(arg, dict) else None
        if arg is None:
            states[name] = {"value": None, "ptr": None, "lit": "missing"}
        elif isinstance(arg, dict) and arg.get("node") == "ConstRef":
            const = arg.get("name")
            if not (isinstance(const, str) and const):
                raise ValueError(f"constref_without_name {atom_type}")
            states[name] = {"value": const, "ptr": f"{site}/args/{idx}",
                            "lit": "const"}
        else:
            states[name] = {"value": None, "ptr": f"{site}/args/{idx}",
                            "lit": "non_literal"}
    return states, kinds
