# -*- coding: utf-8 -*-
"""effects — ①Set* 三类分类与 Effect 对象生命周期。

口径：
- 效果变量：Assign/LocalAssign 值为 Effect.CreateEffect / Effect.GlobalEffect /
  Effect.Clone 调用时的目标变量名集合（文档顺序；本语料赋值先于使用，成立）。
- Set* 三类只统计"接收者为效果变量且方法名以 Set 开头"的方法调用：
  * handler_slot：SetCondition/SetCost/SetTarget/SetOperation 且首参为函数或名字引用
  * setvalue_param：SetValue 按首参参数类型分桶（function/integer/boolean/
    name_ref/expression/other）——SetValue 三种参数类型：函数/整数/布尔
  * attr_set：其余 Set*（属性数据写入；SetLabel 属此类——标签数据写入，后写覆盖）
  * unknown：无参或首参形态不明的 Set*
- 生命周期：create/global/clone 计数；RegisterEffect（注册对象本身）在 walk 统计。
"""
from ..lua.parse import dotted_name, iter_nodes

SLOTS = ("SetCondition", "SetCost", "SetTarget", "SetOperation")
_LIFECYCLE = {"Effect.CreateEffect": "create", "Effect.GlobalEffect": "global",
              "Effect.Clone": "clone"}


def _targets_of(node):
    t = type(node).__name__
    if t in ("Assign", "LocalAssign"):
        return node.targets, node.values
    return [], []


def collect_effect_vars(tree):
    """pass1：效果变量集合 + 生命周期计数 → (set, dict)。"""
    eff_vars, life = set(), {"create": 0, "global": 0, "clone": 0}
    for n in iter_nodes(tree):
        targets, values = _targets_of(n)
        if not targets:
            continue
        for v in values:
            key = (_LIFECYCLE.get(dotted_name(v.func))
                   if type(v).__name__ == "Call" else None)
            if key:
                life[key] += 1
                for t in targets:
                    name = dotted_name(t)
                    if name:
                        eff_vars.add(name)
    return eff_vars, life


def _is_funcref(arg):
    """函数引用：匿名函数，或可解析为点分名的 Name/Index（如 c55144522.target）。"""
    t = type(arg).__name__
    if t in ("Function", "AnonymousFunction"):
        return True
    if t in ("Name", "Index"):
        return dotted_name(arg) is not None
    return False


def _param_kind(arg):
    """SetValue 首参参数类型（三种：函数/整数/布尔，加动态形态细分）。"""
    t = type(arg).__name__ if arg is not None else "none"
    if t in ("Function", "AnonymousFunction"):
        return "function"
    if t == "Number":
        try:
            return "integer" if float(arg.n).is_integer() else "float"
        except (TypeError, ValueError):
            return "other"
    if t in ("TrueExpr", "FalseExpr"):
        return "boolean"
    if t == "Name" or (t == "Index" and dotted_name(arg) is not None):
        return "name_ref"
    if t in ("Invoke", "Call", "BinaryOp", "Dots"):
        return "expression"
    return "other"


def classify_set(stats, method, args):
    """把一条效果变量上的 Set* 调用归入三类（累加进 stats）。"""
    if not args:
        stats["set_class"]["unknown"] += 1
        return
    first = args[0]
    if method == "SetValue":
        stats["setvalue_param"][_param_kind(first)] += 1
        stats["set_class"]["attr_set"] += 1  # SetValue 本质是属性写入，参数类型另计
        return
    if method in SLOTS and _is_funcref(first):
        stats["set_class"]["handler_slot"] += 1
        stats["slot"][method] += 1
        return
    t = type(first).__name__
    if _is_funcref(first):
        stats["set_class"]["func_arg_other"] += 1
    elif t in ("Number", "TrueExpr", "FalseExpr", "String", "BinaryOp", "UnaryOp"):
        stats["set_class"]["attr_set"] += 1
    else:
        stats["set_class"]["unknown"] += 1
