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
`/functions/<fn>/...` 指针、函数段 RFC6901 解码后与记录 function 不符、
指针解析失败、解析节点不是本族 Duel.<API> 的 Call/Invoke、args 非列表、
存在实参根不是带非空 node 标签的映射、ConstRef 缺有效 name。
全部行（含八个无维族）先过同一身份闸再做维分类；无维行不推导参数。
本层结论仅为调用点参数的节点形态和常量原名，不改族身份与旧 sub_type。
"""
from .chains import resolve

DIMENSIONS = {
    "SEND_TO_DECK": (("sequence", 2),),
    "BANISH": (("position", 1),),
    "SPECIAL_SUMMON": (("position", 6), ("summon_type", 1)),
    "SPECIAL_SUMMON_STEP": (("position", 6), ("summon_type", 1)),
}
FAMILY_API = {"SEND_TO_DECK": "SendtoDeck", "BANISH": "Remove",
              "SPECIAL_SUMMON": "SpecialSummon",
              "SPECIAL_SUMMON_STEP": "SpecialSummonStep",
              "DESTROY": "Destroy", "DRAW": "Draw",
              "LP_DAMAGE": "Damage", "LP_RECOVER": "Recover",
              "SEARCH": "SendtoHand", "SEND_TO_GY": "SendtoGrave",
              "SEND_TO_HAND": "SendtoHand",
              "SPECIAL_SUMMON_COMPLETE": "SpecialSummonComplete"}


def _unescape(token):
    """RFC6901 段解码，顺序与 resolve 一致（先 ~1 再 ~0），只解一次。"""
    return token.replace("~1", "/").replace("~0", "~")


def identity(script, site, function, atom_type=None):
    """记录身份闸（全部行先过，含无维族）：site 须为 functions 下的
    RFC6901 指针，函数段解码后与记录 function 相符；解析节点须为 Duel 的
    Call/Invoke 且 args 为列表；给出 atom_type 时还须与本族 API 相符。
    驱动与核验器一律给出 atom_type（族方法全量校验）；省略时只保留调用
    形态闸（供身份单测直接喂函数名对照）。返回调用节点。"""
    if not (isinstance(site, str) and site.startswith("/")):
        raise ValueError(f"record_without_site {function}")
    tokens = site.split("/")
    if len(tokens) < 3 or tokens[1] != "functions":
        raise ValueError(f"site_function_mismatch {function}")
    if _unescape(tokens[2]) != function:
        raise ValueError(f"site_function_mismatch {function}")
    node, method = _duel_call(resolve(script, site))
    if atom_type is not None:
        api = FAMILY_API.get(atom_type)
        if method != api:
            raise ValueError(
                f"site_api_mismatch {atom_type}: {method} != {api}")
    if not isinstance(node.get("args"), list):
        raise ValueError(f"args_not_list {atom_type}")
    return node


def _duel_call(node):
    """调用形态闸：Duel 接收者的 Call/Invoke（双形态同口径），返回
    (节点, 方法名)；非调用节点/非 Duel 接收者为脚本级错误。"""
    if isinstance(node, dict) and node.get("node") == "Call":
        callee = node.get("callee") or {}
        if callee.get("node") == "Field"                 and (callee.get("obj") or {}).get("id") == "Duel":
            return node, callee.get("name")
    elif isinstance(node, dict) and node.get("node") == "Invoke"             and (node.get("obj") or {}).get("id") == "Duel":
        return node, node.get("method")
    raise ValueError("site_not_call")


def _duel_api(node, atom_type):
    """校验 site 节点是本族的 Duel.<API> 调用（Call/Invoke 双形态，
    与 sites/treewalk 同口径），返回节点；否则脚本级错误。"""
    node, method = _duel_call(node)
    api = FAMILY_API.get(atom_type)
    if method != api:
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
