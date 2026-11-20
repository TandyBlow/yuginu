# -*- coding: utf-8 -*-
"""setclass — Set* 三类分类（接口含义口径，同 v3）。

仅对接收者解析为已确认效果变量的 Set* 调用分类（N/U/未绑定接收者由
walk.py 记 receiver_unknown）：
- handler_slot：SetCondition/Cost/Target/Operation 四槽位且首参为函数引用；
- setvalue：SetValue 按首参参数类型分桶（name_ref 仅名字引用，指向类型未解析）；
- attr_set：属性数据（名字/索引/字面量常量）；inline_func：非槽位 Set* 传
  函数字面量；unknown：形态不明。
函数字面量内的 Set* 不识别（表达式位置局限同前）。
"""
from ..lua.parse import dotted_name

SLOTS = ("SetCondition", "SetCost", "SetTarget", "SetOperation")


def _is_funcref(arg):
    t = type(arg).__name__
    if t in ("Function", "AnonymousFunction"):
        return True
    if t in ("Name", "Index"):
        return dotted_name(arg) is not None
    return False


def _param_kind(arg):
    """SetValue 首参参数类型。name_ref 只是名字引用，指向类型未解析。"""
    t = type(arg).__name__ if arg is not None else "none"
    if t in ("Function", "AnonymousFunction"):
        return "function"
    if t == "Number":
        try:
            return "integer" if float(arg.n).is_integer() else "float"
        except (TypeError, ValueError):
            return "other"
    if t == "UMinusOp" and type(arg.operand).__name__ == "Number":
        return "integer"
    if t in ("TrueExpr", "FalseExpr"):
        return "boolean"
    if t == "Name" or (t == "Index" and dotted_name(arg) is not None):
        return "name_ref"
    if t.endswith("Op") or t in ("Invoke", "Call", "Dots", "Varargs"):
        return "expression"
    return "other"


def classify_set(stats, detail, method, args, line):
    if method == "SetValue":
        kind = _param_kind(args[0] if args else None)
        stats["setvalue_param"][kind] += 1
        stats["set_class"]["setvalue"] += 1
        detail.append(("setvalue", kind, line, method))
        return
    if method in SLOTS and args and _is_funcref(args[0]):
        stats["set_class"]["handler_slot"] += 1
        stats["slot"][method] += 1
        detail.append(("slot", method, line, ""))
        return
    t = type(args[0]).__name__ if args else "none"
    if not args:
        bucket = "unknown"
    elif t in ("Function", "AnonymousFunction"):
        bucket = "inline_func"
    elif t in ("Name", "Index", "Number", "TrueExpr", "FalseExpr", "String") \
            or (t == "UMinusOp" and type(args[0].operand).__name__ == "Number"):
        bucket = "attr_set"
    else:
        bucket = "unknown"
    stats["set_class"][bucket] += 1
    detail.append(("set_class", f"{method}:{bucket}", line, ""))
