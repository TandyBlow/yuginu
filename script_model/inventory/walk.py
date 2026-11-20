# -*- coding: utf-8 -*-
"""walk — ①结构统计 v2：通用调用面/控制流/函数与 chk/aux 三口径。

口径（v2 评审修正）：
- chk0_if：If 的 test 是 EqToOp/NotEqToOp 且一侧为名字 chk、另一侧为整数 0——
  `chk==1` 不计入。chkc_if：test 为名字 chkc。两处只在主循环计一次。
- ctrl：If/ElseIf 只聚合计数；特殊结构（While/Repeat/Fornum/Forin/Goto/Label/
  Break/multi_return/multi_assign/multi_local/vararg_use）聚合并进明细。
- aux 三口径（aux./Auxiliary. 前缀归一）：
  * aux_calls：被调用的 aux.X；aux_refs：实参/表达式位置被引用的 aux.X
  * aux_defs：(名字, 形态)：func=可调用（函数定义或赋函数字面量）/
    field_nil=赋值为 nil / field_other=赋其它值（=nil 不是函数定义）
  库文件（utility/procedure）与卡片脚本同一套口径；依赖判定见 auxcheck.py。
- 返回 (stats, detail)：stats→stats_json；detail→(construct,key,line,extra) 行，
  入 detail 表（可追溯到文件与行号，行号取 luaparser _first_token）。
"""
from collections import Counter

from ..lua.parse import dotted_name, invoke_parts, iter_nodes, node_line
from .effects import scan_effect_vars
from .setclass import classify_set

_CTRL_DETAIL = ("While", "Repeat", "Fornum", "Forin", "Goto", "Label", "Break")
_FUNCS = ("Function", "LocalFunction", "Method")
_AUX_PREFIXES = ("aux", "Auxiliary")
_CMP_OPS = ("EqToOp", "NotEqToOp")


def _empty():
    return {
        "calls": Counter(), "methods": Counter(),
        "aux_calls": Counter(), "aux_refs": Counter(), "aux_defs": [],
        "set_class": Counter(), "setvalue_param": Counter(), "slot": Counter(),
        "receiver_unknown": Counter(),
        "lifecycle": {"create": 0, "global_effect": 0, "clone": 0, "register": 0},
        "func": {"defs": 0, "vararg_defs": 0, "anon": 0},
        "chk": {"funcs_with_chk": 0, "chk0_if": 0, "chkc_if": 0},
        "ctrl": Counter(),
    }


def _aux_name(d):
    parts = d.split(".", 1)
    return parts[1] if len(parts) == 2 and parts[0] in _AUX_PREFIXES and parts[1] else None


def _is_chk0(test):
    """EqToOp/NotEqToOp，一侧名字 chk、另一侧整数 0。"""
    if type(test).__name__ not in _CMP_OPS:
        return False
    for a, b in ((test.left, test.right), (test.right, test.left)):
        if type(a).__name__ == "Name" and str(a.id) == "chk" \
                and type(b).__name__ == "Number" and float(b.n) == 0:
            return True
    return False


def walk_file(tree):
    """两遍扫描 → (stats, detail)。"""
    stats, detail = _empty(), []
    eff_ids, life = scan_effect_vars(tree, detail)
    stats["lifecycle"].update(life)

    for n in iter_nodes(tree):
        t = type(n).__name__
        if t == "Call":
            key = dotted_name(n.func) or "<complex>"
            stats["calls"][key] += 1
            aname = _aux_name(key) if key != "<complex>" else None
            if aname:
                stats["aux_calls"][aname] += 1
                detail.append(("aux_call", aname, node_line(n), ""))
        elif t == "Index":
            d = dotted_name(n)
            if d:
                aname = _aux_name(d)
                if aname:
                    stats["aux_refs"][aname] += 1
                    detail.append(("aux_ref", aname, node_line(n), ""))
        elif t == "Invoke":
            recv, method = invoke_parts(n)
            stats["methods"][method] += 1
            if method == "RegisterEffect":
                stats["lifecycle"]["register"] += 1
                detail.append(("lifecycle", "register", node_line(n), str(recv)))
            elif method.startswith("Set"):
                if id(n) in eff_ids:
                    classify_set(stats, detail, method, n.args, node_line(n))
                else:
                    stats["receiver_unknown"][method] += 1
                    detail.append(("receiver_unknown", method, node_line(n), str(recv)))
        elif t == "If":
            stats["ctrl"]["If"] += 1
            if _is_chk0(n.test):
                stats["chk"]["chk0_if"] += 1
                detail.append(("chk0", "", node_line(n), ""))
            elif type(n.test).__name__ == "Name" and str(n.test.id) == "chkc":
                stats["chk"]["chkc_if"] += 1
                detail.append(("chkc", "", node_line(n), ""))
        elif t == "ElseIf":
            stats["ctrl"]["ElseIf"] += 1
        elif t in _CTRL_DETAIL:
            stats["ctrl"][t] += 1
            detail.append(("ctrl", t, node_line(n), ""))
        elif t in _FUNCS:
            stats["func"]["defs"] += 1
            if any(type(a).__name__ in ("Dots", "Varargs") for a in n.args):
                stats["func"]["vararg_defs"] += 1
                detail.append(("ctrl", "vararg_def", node_line(n), ""))
            if "chk" in {dotted_name(a) for a in n.args}:
                stats["chk"]["funcs_with_chk"] += 1
            fd = dotted_name(getattr(n, "name", None))
            aname = _aux_name(fd) if fd else None
            if aname:
                stats["aux_defs"].append((aname, "func"))
                detail.append(("aux_def", aname, node_line(n), "func"))
        elif t == "AnonymousFunction":
            stats["func"]["anon"] += 1
            stats["func"]["defs"] += 1
            if any(type(a).__name__ in ("Dots", "Varargs") for a in n.args):
                stats["func"]["vararg_defs"] += 1
                detail.append(("ctrl", "vararg_def", node_line(n), "anon"))
        elif t == "Dots":
            stats["ctrl"]["vararg_use"] += 1
            detail.append(("ctrl", "vararg_use", node_line(n), ""))
        elif t == "Return" and len(n.values) > 1:
            stats["ctrl"]["multi_return"] += 1
            detail.append(("ctrl", "multi_return", node_line(n), ""))
        elif t in ("Assign", "LocalAssign"):
            if len(n.targets) > 1:
                key = "multi_assign" if t == "Assign" else "multi_local"
                stats["ctrl"][key] += 1
                detail.append(("ctrl", key, node_line(n), ""))
            padded = list(n.values) + [None] * len(n.targets)
            for tgt, val in zip(n.targets, padded):
                td = dotted_name(tgt)
                aname = _aux_name(td) if td else None
                if not aname:
                    continue
                vt = type(val).__name__ if val is not None else "none"
                kind = ("func" if vt in ("Function", "AnonymousFunction")
                        else "field_nil" if vt == "Nil" else "field_other")
                stats["aux_defs"].append((aname, kind))
                detail.append(("aux_def", aname, node_line(n), kind))

    stats["aux_defs"] = sorted(set(stats["aux_defs"]))
    return stats, detail
