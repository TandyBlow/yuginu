# -*- coding: utf-8 -*-
"""wire.references — 卡内函数引用边：根对象解析 + 三形态引用扫描。

契约 v2：扁平绑定允许保守丢失、不得误认——限定名不免根对象遮蔽
（local s=cfg 之后 s.destroy() 不得匹配卡内 s.destroy）。根解析序：
函数内扁平绑定（params/局部赋值/循环变量/LocalFuncDef；任何非 GetID
绑定即遮蔽；嵌套闭包与块内同名写入并入本层＝更保守方向）→ top_body
扁平绑定（GetID() 绑定=卡自表）→ 仍未绑定＝root_unresolved。
引用三形态，指针一律表达式级：Call callee（Field 点路径）、Call 实参、
Invoke 实参（Name/Field 值引用）；消费 API、实参位、Invoke 接收者随边
记录。效果侧 creation/attrs/handlers 不在此成边（规范证据根=函数体）。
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


def flat_binds(block):
    """块内扁平绑定：名 → self|other（后写覆盖；闭包/块内同名并入=保守）。"""
    binds = {}
    for _p, n in walk_nodes(block or {}, ""):
        tag = n.get("node")
        if tag in ("LocalAssign", "Assign"):
            targets, values = n.get("targets") or [], n.get("values") or []
            for i, t in enumerate(targets):
                if isinstance(t, dict) and t.get("node") == "Name":
                    v = values[i] if i < len(values) else (
                        values[-1] if values else None)
                    binds[t["id"]] = "self" if _is_getid(v) else "other"
        elif tag == "LocalFuncDef":
            binds[n.get("name")] = "other"
        elif tag == "ForNumStep":
            binds[n.get("var")] = "other"
        elif tag == "ForInStep":
            binds.update({t: "other" for t in n.get("targets") or []})
    return binds


def card_context(script):
    """(函数键集, top 绑定, 赋值绑定{fn}, 参数表{fn})——params 独立成表；
    赋值绑定保留全部（含对形参的改写），供注册边接收者身份判别。"""
    keys = set(script.get("functions") or {})
    top = flat_binds(script.get("top_body"))
    assigns, params = {TOP: {}}, {TOP: set()}
    for fname, fndef in (script.get("functions") or {}).items():
        params[fname] = set(fndef.get("params") or [])
        assigns[fname] = flat_binds(fndef.get("body"))
    return keys, top, assigns, params


def card_roots(keys):
    """限定函数键的根前缀（s.repop→s；lib 的 Auxiliary.*→Auxiliary）。"""
    return {k.split(".")[0] for k in keys if "." in k}


def root_state(root, fname, ctx):
    """根对象解析：形参/局部绑定遮蔽 → top 绑定 → 未绑定但为本脚本
    函数键根前缀（全局自表，如 lib 的 Auxiliary）→ 未知。"""
    keys, top, assigns, params = ctx
    view = {**{p: "other" for p in params.get(fname, ())},
            **assigns.get(fname, {})}
    if root in view:
        return SELF if view[root] == "self" else SHADOWED
    if root in top:
        return SELF if top[root] == "self" else SHADOWED
    return SELF if root in card_roots(keys) else UNRESOLVED_ROOT


def _api(callee):
    if callee.get("node") == "Field" and (callee.get("obj") or {}).get("node") == "Name":
        return callee["obj"]["id"] + "." + str(callee.get("name"))
    if callee.get("node") == "Name":
        return str(callee.get("id"))
    return "?"


def _field_key(node):
    if isinstance(node, dict) and node.get("node") == "Field" \
            and (node.get("obj") or {}).get("node") == "Name":
        return node["obj"]["id"] + "." + str(node.get("name")), \
            node["obj"]["id"]
    return None, None


def _scan_args(args, base, fname, ctx, consumer, edges, receiver=None):
    for i, a in enumerate(args):
        key, root = _field_key(a)
        if key and key in ctx[0] and root_state(root, fname, ctx) == SELF:
            edges.append(dict(src=fname, dst=key, mechanism="value_arg",
                              consumer=consumer, arg_index=i,
                              ptr=f"{base}/{i}", receiver=receiver))


def scan_edges(script):
    """全部引用边 + 动态 callee 计数（解析完整性标记用）。

    边：src（词法所在函数/TOP）、dst（被引函数键）、mechanism
    （call|value_arg）、consumer（消费 API）、arg_index、ptr（表达式级）、
    receiver（Invoke 接收者名，仅 Invoke）。"""
    ctx = card_context(script)
    edges, dynamic = [], 0
    holders = [(TOP, script.get("top_body") or {}, "/top_body")] + [
        (f, d.get("body") or {}, f"/functions/{escape(f)}/body")
        for f, d in (script.get("functions") or {}).items()]
    for fname, block, base in holders:
        for ptr, n in walk_nodes(block, base):
            tag = n.get("node")
            if tag == "Call":
                callee = n.get("callee") or {}
                key, root = _field_key(callee)
                if key and key in ctx[0] and root_state(root, fname,
                                                        ctx) == SELF:
                    edges.append(dict(src=fname, dst=key, mechanism="call",
                                      consumer=key, arg_index=None,
                                      ptr=ptr + "/callee", receiver=None))
                elif callee.get("node") not in ("Name", "Field"):
                    dynamic += 1  # 动态 callee：唯一可证入口不可声明
                _scan_args(n.get("args") or [], ptr + "/args", fname, ctx,
                           _api(callee), edges)
            elif tag == "Invoke":
                obj = n.get("obj") or {}
                receiver = obj.get("id") if obj.get("node") == "Name" else None
                _scan_args(n.get("args") or [], ptr + "/args", fname, ctx,
                           "invoke:" + str(n.get("method")), edges, receiver)
    return edges, dynamic
