# -*- coding: utf-8 -*-
"""wire.map — V2 函数体 → 三类动作原子记录：LP_RECOVER / DESTROY / SEARCH。

- Duel 调用恒为 Call(Field(Name "Duel", 方法), 实参)；span 取自外围步骤，
  步骤表达式全遍历（实参列表/分支与循环条件不漏检）；
- LP_RECOVER ← Duel.Recover(玩家, 数量, reason)，数量仅字面量时记录；
- DESTROY ← Duel.Destroy(组, reason)，目标表达式保真，数量不可知记 None；
- SEARCH ← SendtoHand 组实参在**调用时点**沿本地绑定解析（后续重绑定不
  影响先前调用）：LOCATION_DECK 选卡→确认（名字别名限深跟随）；显式其他
  LOCATION_*→可证明非检索无记录；来源非选卡或无法解析→unresolved 留 via；
- 不携带 base_value/权重；局限：绑定表不区分遮蔽，跨函数视为未解析。
"""

WIRED_TYPES = ("LP_RECOVER", "DESTROY", "SEARCH")


def _walk_calls(expr, out, span):
    """收集 expr 树内全部 Duel.X 调用为 (方法名, 节点, 外围步骤 span)。"""
    if isinstance(expr, list):
        for v in expr:
            _walk_calls(v, out, span)
        return
    if not isinstance(expr, dict):
        return
    if (expr.get("node") == "Call"
            and (expr.get("callee") or {}).get("node") == "Field"
            and (expr["callee"].get("obj") or {}).get("id") == "Duel"):
        out.append((expr["callee"].get("name"), expr, span))
    for v in expr.values():
        _walk_calls(v, out, span)


def _visit(block, bindings, records, ctx):
    """按步骤遍历：表达式调用时点扫描；LocalAssign/Assign 先扫值后绑定
    （RHS 内的调用看到的是赋值前的绑定，与 Lua 求值序一致）。分支/循环
    体以绑定快照进入（分支内重绑定不外泄）。"""
    if not isinstance(block, dict):
        return
    for step in block.get("body") or []:
        if not isinstance(step, dict):
            continue
        span, tag = step.get("span"), step.get("node")
        if tag in ("LocalAssign", "Assign"):
            vals = step.get("values") or []
            for v in vals:
                _scan(v, span, bindings, records, ctx)
            for i, t in enumerate(step.get("targets") or []):
                if i < len(vals) and t.get("node") == "Name":
                    bindings[t["id"]] = vals[i]
        elif tag == "CallStep":
            _scan(step.get("expr"), span, bindings, records, ctx)
        elif tag == "ReturnStep":
            for v in step.get("values") or []:
                _scan(v, span, bindings, records, ctx)
        elif tag == "IfStep":
            for br in step.get("branches") or []:
                _scan(br.get("cond"), span, bindings, records, ctx)
                _visit(br.get("body"), dict(bindings), records, ctx)
            if step.get("orelse"):
                _visit(step["orelse"], dict(bindings), records, ctx)
        elif tag == "DoStep":
            _visit(step.get("body"), bindings, records, ctx)
        elif tag == "WhileStep":
            _scan(step.get("cond"), span, bindings, records, ctx)
            _visit(step.get("body"), dict(bindings), records, ctx)
        elif tag == "RepeatStep":
            _visit(step.get("body"), dict(bindings), records, ctx)
            _scan(step.get("cond"), span, bindings, records, ctx)
        elif tag == "ForNumStep":
            for k in ("start", "stop", "step"):
                _scan(step.get(k), span, bindings, records, ctx)
            _visit(step.get("body"), dict(bindings), records, ctx)
        elif tag == "ForInStep":
            for e in step.get("iter_exprs") or []:
                _scan(e, span, bindings, records, ctx)
            _visit(step.get("body"), dict(bindings), records, ctx)


def _find_callee(expr, name):
    found = []
    _walk_calls(expr, found, None)
    return next((_e for n, _e, _s in found if n == name), None)


def _has_const(expr, const):
    out = []

    def walk(x):
        if isinstance(x, dict):
            if x.get("node") == "ConstRef" and x.get("name") == const:
                out.append(x)
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)

    walk(expr)
    return bool(out)


def _lit(args, i):
    if len(args) > i and args[i].get("node") == "Lit":
        return args[i].get("value")
    return None


def _const_names(expr):
    out = []

    def walk(x):
        if isinstance(x, dict):
            if x.get("node") == "ConstRef":
                out.append(x.get("name"))
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)

    walk(expr)
    return out


def _src(e):
    if not isinstance(e, dict):
        return None
    if e["node"] == "Name":
        return e["id"]
    if e["node"] == "Lit":
        return repr(e.get("value"))
    if e["node"] == "ConstRef":
        return e["name"]
    return f"<{e['node']}>"


def _resolve_select(expr, bindings, depth=0):
    """沿名字别名（限深）解析到 SelectMatchingCard 节点；None=不可解析。"""
    while isinstance(expr, dict) and expr.get("node") == "Name":
        if depth >= 8 or expr.get("id") not in bindings:
            return None
        expr, depth = bindings[expr["id"]], depth + 1
    if isinstance(expr, dict):
        return _find_callee(expr, "SelectMatchingCard")
    return None


def _explicit_nondeck(sel):
    """选卡调用的区域实参全为显式非 DECK 的 LOCATION_* → 可证明非检索。"""
    consts = [c for c in _const_names(sel) if c.startswith("LOCATION_")]
    return bool(consts) and "LOCATION_DECK" not in consts


def _search_record(send, span, bindings, records, cid, path, fname):
    arg0 = (send.get("args") or [{}])[0]
    via = _src(arg0)
    base = {"card_id": cid, "path": path, "function": fname, "span": span,
            "atom_type": "SEARCH", "sub_type": "", "quantity": None,
            "via": via}
    sel = _resolve_select(arg0, bindings)
    if sel is not None and _has_const(sel, "LOCATION_DECK"):
        records.append({**base, "source_locations": ["DECK"],
                        "linkage": "confirmed"})
        return
    if sel is not None and _explicit_nondeck(sel):
        return  # 可证明非 DECK 选卡：不是检索
    records.append({**base, "source_locations": [], "linkage": "unresolved"})


def _scan(expr, span, bindings, records, ctx):
    """扫描单棵表达式：Recover/Destroy 记录；SendtoHand 调用时点解析。"""
    found = []
    _walk_calls(expr, found, span)
    cid, path, fname = ctx
    for name, node, sp in found:
        args = node.get("args") or []
        if name == "Recover":
            records.append({
                "card_id": cid, "path": path, "function": fname,
                "span": sp, "atom_type": "LP_RECOVER",
                "amount": _lit(args, 1), "quantity": None,
                "player_arg": _src(args[0] if args else None)})
        elif name == "Destroy":
            records.append({
                "card_id": cid, "path": path, "function": fname,
                "span": sp, "atom_type": "DESTROY",
                "target": _src(args[0] if args else None), "quantity": None})
        elif name == "SendtoHand":
            _search_record(node, sp, bindings, records, cid, path, fname)


def map_script(script):
    """一张 CardScript 的函数体 → 接线记录列表（不携带评分参数）。"""
    records = []
    path = (script.get("source") or {}).get("path", "")
    for fname, fndef in (script.get("functions") or {}).items():
        _visit(fndef.get("body"), {}, records,
               (script.get("card_id"), path, fname))
    return records
