# -*- coding: utf-8 -*-
"""wire.map — V2 函数体 → 三类动作原子记录：LP_RECOVER / DESTROY / SEARCH。

- 探测形态：Duel 调用恒为 Call(Field(Name "Duel", 方法), 实参)；
- LP_RECOVER ← Duel.Recover(玩家, 数量, reason)：数量仅实参为字面量时记录；
- DESTROY ← Duel.Destroy(组, reason)：目标表达式保真，数量静态不可知记 None；
- SEARCH ← 同函数内 SelectMatchingCard(含 LOCATION_DECK 实参) + SendtoHand；
- 记录不携带 base_value/权重（评分层所有）；每条可溯源 (path, function, span)。
"""
import json

WIRED_TYPES = ("LP_RECOVER", "DESTROY", "SEARCH")


def _walk(node, fn):
    """深度优先遍历步骤树，产出 (表达式节点) —— 块/分支/循环全展开。"""
    if isinstance(node, dict):
        if node.get("node") == "Block":
            for step in node.get("body") or []:
                yield from _exprs_of_step(step, fn)
        return
    for v in (node.values() if isinstance(node, dict) else node):
        yield from _walk(v, fn)


def _exprs_of_step(step, fn):
    if not isinstance(step, dict):
        return
    tag = step["node"]
    if tag == "DoStep":
        yield from _walk(step.get("body"), fn)
    elif tag == "IfStep":
        for br in step.get("branches") or []:
            yield from _walk(br.get("body"), fn)
        if step.get("orelse"):
            yield from _walk(step["orelse"], fn)
    elif tag in ("WhileStep", "RepeatStep", "ForNumStep", "ForInStep"):
        yield from _walk(step.get("body"), fn)
    elif tag in ("CallStep", "LocalAssign", "Assign", "ReturnStep"):
        for e in step.get("exprs") or []:
            yield e
        for e in step.get("values") or []:
            yield e
        yield step.get("expr")


def _duel_calls(expr, out):
    """收集 expr 树内全部 Duel.X 调用节点。"""
    if not isinstance(expr, dict):
        return
    if (expr.get("node") == "Call"
            and (expr.get("callee") or {}).get("node") == "Field"
            and (expr["callee"].get("obj") or {}).get("id") == "Duel"):
        out.append(expr)
    for v in expr.values():
        if isinstance(v, (dict, list)):
            _duel_calls(v, out)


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


def map_script(script):
    """一张 CardScript 的函数体 → 接线记录列表（不携带评分参数）。"""
    records = []
    path = (script.get("source") or {}).get("path", "")
    cid = script.get("card_id")
    for fname, fndef in (script.get("functions") or {}).items():
        exprs = list(_walk(fndef.get("body"), fname))
        calls = []
        for e in exprs:
            _duel_calls(e, calls)
        by_name = {}
        for c in calls:
            by_name.setdefault(c["callee"]["name"], []).append(c)
        for c in by_name.get("Recover", []):
            records.append({
                "card_id": cid, "path": path, "function": fname,
                "span": c.get("span"), "atom_type": "LP_RECOVER",
                "amount": _lit(c.get("args") or [], 1),
                "quantity": None, "player_arg": _src((c.get("args") or
                                                      [None])[0])})
        for c in by_name.get("Destroy", []):
            records.append({
                "card_id": cid, "path": path, "function": fname,
                "span": c.get("span"), "atom_type": "DESTROY",
                "target": _src((c.get("args") or [None])[0]),
                "quantity": None})
        if by_name.get("SendtoHand") and by_name.get("SelectMatchingCard"):
            deck = any("LOCATION_DECK" in _const_names(sel)
                       for sel in by_name["SelectMatchingCard"])
            if deck:
                records.append({
                    "card_id": cid, "path": path, "function": fname,
                    "span": by_name["SendtoHand"][0].get("span"),
                    "atom_type": "SEARCH", "sub_type": "",
                    "source_locations": ["DECK"], "quantity": None})
    return records


def dump_records(records):
    return json.dumps(records, ensure_ascii=False, indent=1)
