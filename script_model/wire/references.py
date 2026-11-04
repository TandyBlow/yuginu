# -*- coding: utf-8 -*-
"""wire.references — 卡内函数引用边：位置化绑定 + 三形态引用扫描。

契约 v2：允许保守丢失、不得误认。绑定按源码位置求值（先值后绑、
后写覆盖——较早调用点不得使用较晚的最终绑定）；块内同名/嵌套闭包写入
并入本层=更保守；未调用闭包与 LocalFuncDef 体不成边（词法≠执行）；
对函数字段本身的赋值（s.destroy=other）自该点起使该键失效。
根解析序：函数内位置绑定 → top_body 最终绑定（函数在 top 之后执行）
→ 未绑定但为本脚本函数键根前缀（lib 的 Auxiliary）→ 未知。
三形态：Call callee（Field 点路径/Name 裸名）、Call 实参、Invoke 实参；
指针一律表达式级；消费 API、实参位、Invoke 接收者随边记录。
"""
from .summon_structure import nodes as walk_nodes
from .walk import escape

SELF, SHADOWED, UNRESOLVED_ROOT = "self_table", "root_shadowed", "root_unresolved"
SLOT_ROLES = {"SetOperation": "operation", "SetCost": "cost",
              "SetCondition": "condition", "SetTarget": "target",
              "SetValue": "value"}
TOP = "::top::"


def _is_getid(node):
    return isinstance(node, dict) and node.get("node") == "Call" \
        and (node.get("callee") or {}).get("node") == "Name" \
        and node["callee"].get("id") == "GetID"


def flat_binds(block, namespace_top=False):
    """块的最终扁平绑定：名 → self|other（供函数初值/接收者改写判别）。

    namespace_top：顶层扫描时 TableLit 值=命名空间自声明（lib 的
    Auxiliary={}，该表恰为限定函数键的根）记 self；函数内 TableLit
    一律 other（局部表不等于命名空间）。"""
    binds = {}
    for _p, n in walk_nodes(block or {}, ""):
        tag = n.get("node")
        if tag in ("LocalAssign", "Assign"):
            targets, values = n.get("targets") or [], n.get("values") or []
            for i, t in enumerate(targets):
                if isinstance(t, dict) and t.get("node") == "Name":
                    v = values[i] if i < len(values) else (
                        values[-1] if values else None)
                    if _is_getid(v) and "GetID" not in binds:
                        binds[t["id"]] = "self"
                    elif namespace_top and isinstance(v, dict) \
                            and v.get("node") == "TableLit":
                        binds[t["id"]] = "self"
                    else:
                        binds[t["id"]] = "other"
        elif tag == "LocalFuncDef":
            binds[n.get("name")] = "other"
        elif tag == "ForNumStep":
            binds[n.get("var")] = "other"
        elif tag == "ForInStep":
            binds.update({t: "other" for t in n.get("targets") or []})
    return binds


def card_context(script):
    """(函数键集, top 最终绑定, 最终赋值名表{fn}, 有序参数表{fn})。"""
    keys = set(script.get("functions") or {})
    top = flat_binds(script.get("top_body"), namespace_top=True)
    assigns, params = {TOP: set(top)}, {TOP: []}
    for fname, fndef in (script.get("functions") or {}).items():
        params[fname] = list(fndef.get("params") or [])
        assigns[fname] = set(flat_binds(fndef.get("body")))
    return keys, top, assigns, params


def card_roots(keys):
    return {k.split(".")[0] for k in keys if "." in k}


def root_state(root, binds, keys):
    if root in binds:
        return SELF if binds[root] == "self" else SHADOWED
    return SELF if root in card_roots(keys) else UNRESOLVED_ROOT


def _field_key(node):
    if isinstance(node, dict) and node.get("node") == "Field" \
            and (node.get("obj") or {}).get("node") == "Name":
        return node["obj"]["id"] + "." + str(node.get("name")), \
            node["obj"]["id"]
    return None, None


def _api(callee):
    if callee.get("node") == "Field" \
            and (callee.get("obj") or {}).get("node") == "Name":
        return callee["obj"]["id"] + "." + str(callee.get("name"))
    if callee.get("node") == "Name":
        return str(callee.get("id"))
    return "?"
