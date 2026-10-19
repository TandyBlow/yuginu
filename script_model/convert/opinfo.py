# -*- coding: utf-8 -*-
"""opinfo — OpInfo 提升与类别解析：handlers 引用的处理函数体内
SetOperationInfo 汇入 rec.op_info；CATEGORY 和式展开为符号名列表，
locations 取单常量（多常量/动态形态置 None 留 L2）。
"""
from script_model.format.base import to_dict
from script_model.format.refs import OpInfo

from .expr import _call_parts, cv_expr


def lift(rec, fn_bodies):
    """处理函数体内的 SetOperationInfo → rec.op_info（样例 A/B/C/D 口径）。"""
    for ref in (rec.handlers or {}).values():
        body = fn_bodies.get(ref[3:] if ref.startswith("fn/") else ref)
        if body is None:
            continue
        for st in body.body:
            recv, method = _call_parts(st)
            if recv is not None and method == "SetOperationInfo":
                rec.op_info.append(opinfo([cv_expr(a) for a in st.args],
                                          st.line))


def opinfo(args, span):
    """SetOperationInfo 实参 → OpInfo（类别和式/count/target/locations）。"""
    cats = const_chain(args[1]) if len(args) > 1 else []
    count = args[3] if len(args) > 3 else None
    target = args[4] if len(args) > 4 else None
    locs = const_name(args[5]) if len(args) > 5 else None
    return OpInfo(args=args, span=span, categories=cats or None, count=count,
                  target=target, locations=[locs] if locs else None)


def const_chain(e):
    """CATEGORY_A+CATEGORY_B 的和式展开为符号名列表（节点/dict 均可）。"""
    d = e if isinstance(e, dict) else to_dict(e)
    if d.get("node") == "Paren":
        return const_chain(d.get("expr"))
    if d.get("node") == "BinOp" and d.get("op") == "+":
        return const_chain(d["lhs"]) + const_chain(d["rhs"])
    if d.get("node") == "ConstRef":
        return [d["name"]]
    return []


def const_name(e):
    """和式为单常量时取符号名，否则 None。"""
    chain = const_chain(e)
    return chain[0] if len(chain) == 1 else None
