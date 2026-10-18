# -*- coding: utf-8 -*-
"""effects — 效果变量识别与 Set* 按接口含义分类（①②评审修正版）。

效果变量识别口径：
- Effect.CreateEffect / Effect.GlobalEffect / Effect.Clone 静态调用的赋值目标
- **:Clone() 方法形态**：local e2 = e1:Clone() —— e2 入效果变量集，计 clone
- **别名**：local e3 = e1（e1 已是效果变量）—— e3 入效果变量集
- 作用域：全文件扁平（文档顺序、赋值先于使用）；函数级作用域不作区分（局限已记）

Set* 三类（接收者=效果变量，按接口含义分类）：
- handler_slot：SetCondition/SetCost/SetTarget/SetOperation 且实参为函数或可解析
  点分名（槽位接口即"注册处理函数"，名字引用按函数引用解释）
- setvalue：SetValue，首参参数类型另表（function/integer/boolean/name_ref/
  expression/other——name_ref 仅表示名字引用，指向类型未解析）
- attr_set：其余 Set* 的属性数据写入——**SetType(EFFECT_TYPE_SINGLE) 这类常量名
  引用归此，不算函数引用**；SetLabel（标签数据、后写覆盖）在此类
- inline_func：非四槽位但实参为函数字面量（匿名/内联 function）
- unknown：无法归类的实参形态
- **receiver_unknown：接收者不是已识别效果变量的 Set*** ——不参与上述分类，单独
  计数并进明细（评审要求：未确认的接收者保留记录）

clone 口径：:Clone() 方法与 Effect.Clone 静态都计入 lifecycle.clone。
"""
from ..lua.parse import dotted_name, invoke_parts, node_line

SLOTS = ("SetCondition", "SetCost", "SetTarget", "SetOperation")
_STATICS = {"Effect.CreateEffect": "create", "Effect.GlobalEffect": "global_effect",
            "Effect.Clone": "clone"}


def _is_funcref(arg):
    """函数引用（按槽位接口含义）：函数字面量或可解析点分名。"""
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
    if t.endswith("Op") or t in ("Invoke", "Call", "Dots"):
        return "expression"
    return "other"


def iter_nodes_assigns(tree):
    from ..lua.parse import iter_nodes
    for n in iter_nodes(tree):
        if type(n).__name__ in ("Assign", "LocalAssign"):
            yield n


def collect_effect_vars(tree, detail):
    """pass1：效果变量集（含 Clone/别名）+ 生命周期 → (set, dict)。"""
    eff_vars, life = set(), {"create": 0, "global_effect": 0, "clone": 0}
    for n in iter_nodes_assigns(tree):
        if len(n.targets) != 1:
            continue
        name = dotted_name(n.targets[0])
        if not name or not n.values:
            continue
        v = n.values[0]
        vt = type(v).__name__
        kind = _STATICS.get(dotted_name(v.func)) if vt == "Call" else None
        src, method = invoke_parts(v) if vt == "Invoke" else (None, None)
        vname = dotted_name(v) if vt == "Name" else None
        alias = vname is not None and vname in eff_vars
        if kind or (method == "Clone" and src in eff_vars) or alias:
            if kind:
                life[kind] += 1
            elif method == "Clone":
                life["clone"] += 1
            eff_vars.add(name)
            detail.append(("lifecycle", kind or ("clone" if method == "Clone" else "alias"),
                           node_line(n), name))
    return eff_vars, life


def classify_set(stats, detail, method, args, line):
    """效果变量上的一条 Set* 调用 → 三类（接口含义口径）。"""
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
    elif t in ("Name", "Index", "Number", "TrueExpr", "FalseExpr", "String"):
        bucket = "attr_set"
    elif t == "UMinusOp" and type(args[0].operand).__name__ == "Number":
        bucket = "attr_set"
    else:
        bucket = "unknown"
    stats["set_class"][bucket] += 1
    detail.append(("set_class", f"{method}:{bucket}", line, ""))
