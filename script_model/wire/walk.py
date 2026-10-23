# -*- coding: utf-8 -*-
"""wire.walk — V2 步骤树通用遍历：位置透传、调用时点绑定、分支写入合并。

- visit 按执行序扫描表达式 on_expr(expr, span, bindings)；span 取自外围
  步骤（if 分支条件也用 IfStep 的 span——表达式节点自身无 span）；实参
  列表与分支/循环条件不漏检；
- 绑定按赋值时点更新：先扫值后绑定（RHS 内调用见赋值前绑定，同 Lua），
  多目标赋值先对全部 RHS 求值再统一写入（a,b=b,a 是交换）；目标多于值
  时补 nil 的目标绑 UNKNOWN（不沿用旧绑定）；绑定值 =
  provenance(value, bindings)（类别层提供：名字别名立即解引用，冻结赋值
  时点来源）；
- 分支合并：字面量真分支必然执行，其写入生效；字面量假分支不可达不
  访问；分支必然执行仅当其前条件全为字面量假——开放条件之后（含
  elseif true 与 orelse）一律按条件写入合并：全部分支写入且来源相同才
  保留，否则 UNKNOWN（来源相同=同一来源节点对象，语义同源的驻留在
  类别层；无 orelse 时全假路径绕过所有分支，写入必降 UNKNOWN，绑定值
  恒为来源节点或 UNKNOWN，不落 None）；分支内首次绑定的名字同样回流（扁平绑定表不区分遮蔽）；
  while/for 体 0 次可进入 → 写入降 UNKNOWN；repeat 先行至少
  一次 → 体写入按实际值保留。
"""

UNKNOWN = object()  # 绑定值哨兵：来源未知


def _lit_truth(cond):
    """字面量条件的 Lua 真值；非字面量返回 None（开放条件）。"""
    if isinstance(cond, dict) and cond.get("node") == "Lit":
        v = cond.get("value")
        return v is not None and v is not False
    return None


def escape(token):
    """JSON Pointer (RFC 6901)：~→~0、/→~1；函数名（含点）为完整键。"""
    return token.replace("~", "~0").replace("/", "~1")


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
            updates = []
            for i, t in enumerate(step.get("targets") or []):
                if t.get("node") != "Name":
                    continue
                updates.append((t["id"],
                                provenance(vals[i], bindings)
                                if i < len(vals) else UNKNOWN))
                written.add(t["id"])
            for n, p in updates:  # 全部 RHS 求值完才写入
                bindings[n] = p
        elif tag == "CallStep":
            on_expr(step.get("expr"), span, bindings)
        elif tag == "ReturnStep":
            for v in step.get("values") or []:
                on_expr(v, span, bindings)
        elif tag == "IfStep":
            written |= _visit_if(step, span, bindings, on_expr, provenance)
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


def _visit_if(step, span, bindings, on_expr, provenance):
    visited, taken, open_cond = [], False, False
    for br in step.get("branches") or []:
        if taken:
            break  # 链已收口（真分支执行或其前开放分支二选一），后不可达
        lit = _lit_truth(br.get("cond"))
        if lit is False:
            continue  # 字面量假：不可达，不访问
        on_expr(br.get("cond"), span, bindings)
        child = dict(bindings)
        w = visit(br.get("body"), child, on_expr, provenance)
        visited.append((child, w, lit is True and not open_cond))
        if lit is True:
            taken = True
        else:
            open_cond = True  # 开放条件之后无必然执行分支
    if not taken:
        if step.get("orelse"):
            child = dict(bindings)
            w = visit(step["orelse"], child, on_expr, provenance)
            visited.append((child, w, not visited))  # 前无开放条件才必然
        open_path = not step.get("orelse")  # 无 orelse：全假路径绕过所有分支
    else:
        open_path = False
    all_w = set()
    for _c, w, _s in visited:
        all_w |= w
    sure = next(((c, w) for c, w, s in visited if s), None)
    if sure is not None:
        for n in sure[1]:  # 必然执行分支：写入生效（首次绑定也引入）
            bindings[n] = sure[0].get(n, UNKNOWN)
    else:
        for n in all_w:
            vals = [c.get(n, UNKNOWN) for c, w, _s in visited if n in w]
            same = (len(vals) == len(visited) and not open_path
                    and len({id(v) for v in vals}) == 1)
            bindings[n] = vals[0] if same else UNKNOWN
    return all_w
