# -*- coding: utf-8 -*-
"""wire.map — V2 函数体 → 三类动作原子记录：LP_RECOVER / DESTROY / SEARCH。

- 探测形态：Duel 调用恒为 Call(Field(Name "Duel", 方法), 实参)；
- 位置溯源：span 取自外围步骤（调用节点本身不带 span），步骤表达式全遍历
  （实参列表/分支与循环条件不漏检）；
- LP_RECOVER ← Duel.Recover(玩家, 数量, reason)：数量仅字面量时记录；
- DESTROY ← Duel.Destroy(组, reason)：目标表达式保真，数量不可知记 None；
- SEARCH ← SendtoHand 的组实参经本地绑定解析到含 LOCATION_DECK 的
  SelectMatchingCard（关联证实才判检索）；绑定存在但来源非选卡 → 无记录；
  无法确认 → linkage=unresolved 保留原始表达式，不静默；
- 记录不携带 base_value/权重（评分层所有）；已知局限：函数级绑定表不区分
  遮蔽，跨函数来源视为未解析。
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


def _visit(block, calls, bindings):
    """按步骤遍历：调用带外围 span；LocalAssign/Assign 记本地绑定。"""
    if not isinstance(block, dict):
        return
    for step in block.get("body") or []:
        if not isinstance(step, dict):
            continue
        span, tag = step.get("span"), step.get("node")
        if tag in ("LocalAssign", "Assign"):
            vals = step.get("values") or []
            for i, t in enumerate(step.get("targets") or []):
                if i < len(vals) and t.get("node") == "Name":
                    bindings[t["id"]] = vals[i]
            for v in vals:
                _walk_calls(v, calls, span)
        elif tag == "CallStep":
            _walk_calls(step.get("expr"), calls, span)
        elif tag == "ReturnStep":
            for v in step.get("values") or []:
                _walk_calls(v, calls, span)
        elif tag == "IfStep":
            for br in step.get("branches") or []:
                _walk_calls(br.get("cond"), calls, span)
                _visit(br.get("body"), calls, bindings)
            if step.get("orelse"):
                _visit(step["orelse"], calls, bindings)
        elif tag == "DoStep":
            _visit(step.get("body"), calls, bindings)
        elif tag == "WhileStep":
            _walk_calls(step.get("cond"), calls, span)
            _visit(step.get("body"), calls, bindings)
        elif tag == "RepeatStep":
            _visit(step.get("body"), calls, bindings)
            _walk_calls(step.get("cond"), calls, span)
        elif tag == "ForNumStep":
            for k in ("start", "stop", "step"):
                _walk_calls(step.get(k), calls, span)
            _visit(step.get("body"), calls, bindings)
        elif tag == "ForInStep":
            for e in step.get("iter_exprs") or []:
                _walk_calls(e, calls, span)
            _visit(step.get("body"), calls, bindings)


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


def _search_records(calls, bindings, cid, path, fname):
    records = []
    for name, node, span in calls:
        if name != "SendtoHand":
            continue
        arg0 = (node.get("args") or [{}])[0]
        if arg0.get("node") == "Name" and arg0.get("id") in bindings:
            sel = _find_callee(bindings[arg0["id"]], "SelectMatchingCard")
            if sel is not None and _has_const(sel, "LOCATION_DECK"):
                records.append({
                    "card_id": cid, "path": path, "function": fname,
                    "span": span, "atom_type": "SEARCH", "sub_type": "",
                    "source_locations": ["DECK"], "quantity": None,
                    "linkage": "confirmed", "via": _src(arg0)})
            # 绑定可解析但来源非 DECK 选卡：不是检索，无记录
        else:
            records.append({
                "card_id": cid, "path": path, "function": fname,
                "span": span, "atom_type": "SEARCH", "sub_type": "",
                "source_locations": [], "quantity": None,
                "linkage": "unresolved", "via": _src(arg0)})
    return records


def map_script(script):
    """一张 CardScript 的函数体 → 接线记录列表（不携带评分参数）。"""
    records = []
    path = (script.get("source") or {}).get("path", "")
    cid = script.get("card_id")
    for fname, fndef in (script.get("functions") or {}).items():
        calls, bindings = [], {}
        _visit(fndef.get("body"), calls, bindings)
        for name, node, span in calls:
            args = node.get("args") or []
            if name == "Recover":
                records.append({
                    "card_id": cid, "path": path, "function": fname,
                    "span": span, "atom_type": "LP_RECOVER",
                    "amount": _lit(args, 1), "quantity": None,
                    "player_arg": _src(args[0] if args else None)})
            elif name == "Destroy":
                records.append({
                    "card_id": cid, "path": path, "function": fname,
                    "span": span, "atom_type": "DESTROY",
                    "target": _src(args[0] if args else None),
                    "quantity": None})
        records += _search_records(calls, bindings, cid, path, fname)
    return records
