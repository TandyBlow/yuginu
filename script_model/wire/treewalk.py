# -*- coding: utf-8 -*-
"""wire.treewalk — V2 表达式树共享助手：常量收集/Duel 调用收集/静态调用查找。

供 targets.py（S2 分类）与 legacy_search.py（SEARCH 复算）共用；判定逻辑
不在此处——本模块只做无语义的树遍历。
"""


def consts(expr):
    out = []
    if isinstance(expr, dict):
        if expr.get("node") == "ConstRef":
            out.append(str(expr.get("name")))
        for v in expr.values():
            out += consts(v)
    elif isinstance(expr, list):
        for v in expr:
            out += consts(v)
    return out


def duel_calls(expr, out):
    """map._walk_calls 同形遍历：收集全部 Duel.X 静态调用为 (方法, 节点)。"""
    if isinstance(expr, list):
        for v in expr:
            duel_calls(v, out)
        return
    if not isinstance(expr, dict):
        return
    if expr.get("node") == "Call" \
            and (expr.get("callee") or {}).get("node") == "Field" \
            and (expr["callee"].get("obj") or {}).get("id") == "Duel":
        out.append((expr["callee"].get("name"), expr))
    for v in expr.values():
        duel_calls(v, out)


def find_duel(expr, name):
    if isinstance(expr, dict):
        c = expr.get("callee") or {}
        if expr.get("node") == "Call" and c.get("node") == "Field" \
                and (c.get("obj") or {}).get("id") == "Duel" \
                and c.get("name") == name:
            return expr
        for v in expr.values():
            f = find_duel(v, name)
            if f is not None:
                return f
    elif isinstance(expr, list):
        for v in expr:
            f = find_duel(v, name)
            if f is not None:
                return f
    return None
