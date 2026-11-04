# -*- coding: utf-8 -*-
"""auxcheck — aux.* 依赖判定（评审修正版）。

判定口径：
- 覆盖面分"调用"与"引用"两种使用方式：
  * 调用 aux.X(...)：要求 X 可调用——库函数、库中赋函数字面量的字段、本文件
    定义的 func
  * 引用 aux.X（实参/表达式位置）：要求 X 有声明——库函数、库中任何字段初始化
    （含 =nil 的扩展点声明）、本文件任何定义
- **赋值为 nil 不构成函数定义**：库声明为 nil 的字段被"调用"→ 未解析（运行时
  由其它脚本/引擎注入，静态无法确认）；卡片脚本给 aux.X 赋 nil 更不能覆盖任何使用
- 加载关系：卡片脚本 A 定义的 aux.X 只天然覆盖 A 自己的使用；其它脚本的引用/
  调用记 **cross_script（未解析**，列定义文件——加载顺序静态不可知）
- 无论如何无法溯源的记 no_def
输出：unresolved = [(path, name, use, where)]；use ∈ {call, ref}；
where ∈ {cross_script:文件, lib_nil_field, self_nil_field, no_def}
"""


def _merge_defs(rows):
    """rows=[(path, kind, parse_ok, err, stats)] → (lib_funcs, lib_fields, card_defs)"""
    lib_funcs, lib_fields, card_defs = set(), {}, {}
    for path, kind, _ok, _err, stats in rows:
        if not stats:
            continue
        defs = {}
        for name, k in stats.get("aux_defs", []):
            if kind == "lib":
                if k == "func":
                    lib_funcs.add(name)
                    lib_fields[name] = "func"
                else:
                    lib_fields.setdefault(name, k)
            else:
                defs[name] = k
        if kind == "card":
            card_defs[path] = defs
    return lib_funcs, lib_fields, card_defs


def check(rows):
    """rows = [(path, kind, parse_ok, err, stats)] → dict(summary, unresolved)

    计数口径：调用/引用次数按（文件, 名称）去重统计；调用位置级次数以 detail 表
    aux_call/aux_ref 行为准。**库文件自身也是 aux 的使用方**：lib 内调用/引用
    只被 lib 自己的定义覆盖（引擎先载公共库，卡片脚本定义不可能覆盖库内使用）。
    """
    lib_funcs, lib_fields, card_defs = _merge_defs(rows)
    unresolved = []
    n_call = n_ref = n_cov = 0
    for path, kind, _ok, _err, stats in rows:
        if not stats or kind not in ("card", "lib"):
            continue
        if kind == "card":
            own = card_defs.get(path, {})
            others_callable = {n for p, d in card_defs.items() if p != path
                               for n, k in d.items() if k == "func"}
            others_declared = {n for p, d in card_defs.items() if p != path
                               for n in d}
        else:  # lib：只能被 lib 自身覆盖
            own, others_callable, others_declared = {}, set(), set()
        for name in stats.get("aux_calls", {}):
            n_call += 1
            if name in lib_funcs or lib_fields.get(name) == "func":
                n_cov += 1
            elif own.get(name) == "func":
                n_cov += 1
            elif name in others_callable:
                unresolved.append((path, name, "call",
                                   f"cross_script:{_def_files(card_defs, name, path)}"))
            elif lib_fields.get(name) == "field_nil":
                unresolved.append((path, name, "call", "lib_nil_field"))
            elif name in own:
                unresolved.append((path, name, "call", f"self_{own[name]}"))
            else:
                unresolved.append((path, name, "call", "no_def"))
        for name in stats.get("aux_refs", {}):
            if name in stats.get("aux_calls", {}):
                continue  # 调用必然伴随引用，已判
            n_ref += 1
            if name in lib_funcs or name in lib_fields:
                n_cov += 1
            elif name in own:
                n_cov += 1
            elif name in others_declared:
                unresolved.append((path, name, "ref",
                                   f"cross_script:{_def_files(card_defs, name, path)}"))
            else:
                unresolved.append((path, name, "ref", "no_def"))
    return {"calls": n_call, "refs": n_ref, "covered": n_cov,
            "unresolved": unresolved,
            "lib_funcs": len(lib_funcs), "lib_fields": len(lib_fields),
            "card_def_files": sum(1 for d in card_defs.values() if d)}


def _def_files(card_defs, name, exclude):
    return ",".join(sorted(p.split("/")[-1] for p, d in card_defs.items()
                           if p != exclude and name in d)) or "?"
