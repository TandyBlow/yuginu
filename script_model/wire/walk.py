# -*- coding: utf-8 -*-
"""wire.walk — V2 步骤树通用遍历：位置透传、调用时点绑定、分支写入合并。

- visit 按执行序扫描表达式 on_expr(expr, span, bindings)；span 取自外围
  步骤；实参列表与分支/循环条件不漏检；
- 绑定按赋值时点更新：先扫值后绑定（RHS 内调用见赋值前绑定，同 Lua），
  绑定值 = provenance(value, bindings)（类别层提供：名字别名立即解引用，
  冻结赋值时点来源）；
- 分支合并：字面量真分支必然执行，其写入直接生效；字面量假分支不可达不
  访问；开放条件下全部分支写入且来源相同才保留，否则 UNKNOWN（含无
  orelse 的不进入路径）；while/for 体 0 次可进入 → 写入降 UNKNOWN；
  repeat 先行至少一次 → 体写入按实际值保留。
"""

UNKNOWN = object()  # 绑定值哨兵：来源未知


def _lit_truth(cond):
    """字面量条件的 Lua 真值；非字面量返回 None（开放条件）。"""
    if isinstance(cond, dict) and cond.get("node") == "Lit":
        v = cond.get("value")
        return v is not None and v is not False
    return None


def visit(block, bindings, on_expr, provenance):
    """遍历块；返回本块写入的名字集合（供上层合并）。"""
    written = set()
    if not isinstance(block, dict):
        return written
    for step in block.get("body") or []:
        if not isinstance(step, dict):
            continue
        span, tag = step.get("span"), step.get("node")
        if tag in ("LocalAssign", "Assign"):
            vals = step.get("values") or []
            for v in vals:
                on_expr(v, span, bindings)
            for i, t in enumerate(step.get("targets") or []):
                if i < len(vals) and t.get("node") == "Name":
                    bindings[t["id"]] = provenance(vals[i], bindings)
                    written.add(t["id"])
        elif tag == "CallStep":
            on_expr(step.get("expr"), span, bindings)
        elif tag == "ReturnStep":
            for v in step.get("values") or []:
                on_expr(v, span, bindings)
        elif tag == "IfStep":
            written |= _visit_if(step, bindings, on_expr, provenance)
        elif tag == "DoStep":
            written |= visit(step.get("body"), bindings, on_expr,
                             provenance)
        elif tag == "WhileStep":
            on_expr(step.get("cond"), span, bindings)
            written |= _zero_or_more(step.get("body"), bindings, on_expr,
                                     provenance)
        elif tag == "RepeatStep":
            w = visit(step.get("body"), bindings, on_expr, provenance)
            on_expr(step.get("cond"), span, bindings)
            written |= w  # 先行后测至少执行一次：体写入按实际值保留
        elif tag == "ForNumStep":
            for k in ("start", "stop", "step"):
                on_expr(step.get(k), span, bindings)
            written |= _zero_or_more(step.get("body"), bindings, on_expr,
                                     provenance)
        elif tag == "ForInStep":
            for e in step.get("iter_exprs") or []:
                on_expr(e, span, bindings)
            written |= _zero_or_more(step.get("body"), bindings, on_expr,
                                     provenance)
    return written


def _zero_or_more(body, bindings, on_expr, provenance):
    """while/for：体可能 0 次执行，体内对外层变量的写入降 UNKNOWN。"""
    child = dict(bindings)
    w = visit(body, child, on_expr, provenance)
    for n in w:
        if n in bindings:
            bindings[n] = UNKNOWN
    return w


def _visit_if(step, bindings, on_expr, provenance):
    written = set()
    visited, taken = [], False
    for br in step.get("branches") or []:
        if taken:
            break  # 字面量真之后的分支不可达，不访问
        lit = _lit_truth(br.get("cond"))
        if lit is False:
            continue
        on_expr(br.get("cond"), br.get("cond", {}).get("span"), bindings)
        child = dict(bindings)
        w = visit(br.get("body"), child, on_expr, provenance)
        visited.append((child, w, lit is True))
        if lit is True:
            taken = True
    if not taken:
        if step.get("orelse"):
            child = dict(bindings)
            w = visit(step["orelse"], child, on_expr, provenance)
            visited.append((child, w, True))
        open_path = True  # 存在不进入路径（无 orelse）或条件开放
    else:
        open_path = False
    all_w = set()
    for _c, w, _s in visited:
        all_w |= w
    sure = next(((c, w) for c, w, s in visited if s), None)
    if sure is not None:
        for n in sure[1]:  # 必然执行分支：写入直接生效
            if n in bindings:
                bindings[n] = sure[0].get(n, UNKNOWN)
    else:
        for n in all_w:
            if n not in bindings:
                continue
            vals = [c.get(n) for c, w, _s in visited if n in w]
            same = (vals and len(vals) == len(visited) and not open_path
                    and len({id(v) for v in vals}) == 1)
            bindings[n] = vals[0] if same else UNKNOWN
    return written | all_w
