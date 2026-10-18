# -*- coding: utf-8 -*-
"""walk — ①结构统计：通用调用面 / 控制流形态 / 函数与 chk 形态。

口径：
- calls：点分静态调用 a.b(...) 按完整名计数；func 不可解析为纯点分名时记
  '<complex>'。裸全局调用 f(...) 记 'f'。
- methods：方法调用 a:b(...) 按方法名计数（不区分接收者变量）。RegisterEffect
  （注册 Effect 对象本身）另计入 lifecycle 字段。
- ctrl：If/While/Repeat/Fornum/Forin/Goto/Label/Break 节点计数；
  multi_assign=Assign 多目标；multi_local=LocalAssign 多目标；
  multi_return=Return 多值；vararg_use=Dots（...）出现；anon_func=匿名函数。
- func/chk：函数定义计数（Function/LocalFunction/Method）；参数含 chk 的函数数；
  其函数体内直接 If 的 test 子树同时含 chk 与 0 记 chk0_if，含 chkc 记 chkc_if。
- aux：本文件引用与定义的 aux.* 名（供依赖交叉核对）。
  口径：引用=全部点分名 aux.X（调用、实参、嵌套都算）；定义=以 aux.X 为名的
  函数定义或 aux.X=function 赋值（卡片脚本可向 aux 表挂自己的扩展，如
  c2344618 的 fus_mat_hack_exmat_filter）。
"""
from collections import Counter

from ..lua.parse import dotted_name, invoke_parts, iter_nodes
from .effects import classify_set, collect_effect_vars

_CTRL = ("While", "Repeat", "Fornum", "Forin", "Goto", "Label", "Break",
         "If", "ElseIf")
_FUNCS = ("Function", "LocalFunction", "Method")


def _empty():
    return {
        "calls": Counter(), "methods": Counter(), "aux": [], "aux_defined": [],
        "set_class": Counter(), "setvalue_param": Counter(), "slot": Counter(),
        "lifecycle": {"create": 0, "global_effect": 0, "clone": 0, "register": 0},
        "func": {"defs": 0, "vararg_defs": 0, "anon": 0},
        "chk": {"funcs_with_chk": 0, "chk0_if": 0, "chkc_if": 0},
        "ctrl": Counter(),
    }


def _subtree_names(node):
    return {dotted_name(x) for x in iter_nodes(node)
            if type(x).__name__ == "Name"}


def _walk_function(stats, fn, has_name=True):
    stats["func"]["defs"] += 1
    if has_name is False:
        stats["func"]["anon"] += 1
    params = [type(a).__name__ for a in fn.args]
    if "Dots" in params:
        stats["func"]["vararg_defs"] += 1
    pnames = {dotted_name(a) for a in fn.args}
    if "chk" in pnames:
        stats["chk"]["funcs_with_chk"] += 1
        for st in fn.body.body:
            if type(st).__name__ != "If":
                continue
            names = _subtree_names(st.test)
            if "chk" in names and any(type(x).__name__ == "Number" for x in iter_nodes(st.test)):
                stats["chk"]["chk0_if"] += 1
            if "chkc" in names:
                stats["chk"]["chkc_if"] += 1


def walk_file(tree):
    """pass2：全量统计 → stats dict（Counter 序列化为 dict 由调用方处理）。"""
    stats = _empty()
    eff_vars, life = collect_effect_vars(tree)
    stats["lifecycle"]["create"] = life["create"]
    stats["lifecycle"]["global_effect"] = life["global"]
    stats["lifecycle"]["clone"] = life["clone"]

    for n in iter_nodes(tree):
        t = type(n).__name__
        if t == "Call":
            key = dotted_name(n.func) or "<complex>"
            stats["calls"][key] += 1
        elif t == "Index":
            d = dotted_name(n)
            if d and d.startswith("aux."):
                stats["aux"].append(d[4:])
        elif t == "Invoke":
            recv, method = invoke_parts(n)
            stats["methods"][method] += 1
            if method == "RegisterEffect":
                stats["lifecycle"]["register"] += 1
            if recv in eff_vars and method.startswith("Set"):
                classify_set(stats, method, n.args)
        elif t in _CTRL:
            stats["ctrl"][t] += 1
        elif t in _FUNCS:
            _walk_function(stats, n, has_name=(t != "AnonymousFunction"))
            fd = dotted_name(getattr(n, "name", None))
            if fd and fd.startswith("aux."):
                stats["aux_defined"].append(fd[4:])
        elif t == "AnonymousFunction":
            stats["func"]["anon"] += 1
            stats["func"]["defs"] += 1
            if any(type(a).__name__ == "Dots" for a in n.args):
                stats["func"]["vararg_defs"] += 1
        elif t == "Dots":
            stats["ctrl"]["vararg_use"] += 1
        elif t == "Return":
            if len(n.values) > 1:
                stats["ctrl"]["multi_return"] += 1
        elif t == "Assign" and len(n.targets) > 1:
            stats["ctrl"]["multi_assign"] += 1
        elif t == "LocalAssign" and len(n.targets) > 1:
            stats["ctrl"]["multi_local"] += 1
        elif t in ("Assign", "LocalAssign"):
            for tgt in n.targets:
                td = dotted_name(tgt)
                if td and td.startswith("aux."):
                    stats["aux_defined"].append(td[4:])

    stats["aux"] = sorted(set(stats["aux"]))
    stats["aux_defined"] = sorted(set(stats["aux_defined"]))
    return stats
