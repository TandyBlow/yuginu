"""Generic traversal and function resolution over Lua V2 JSON documents."""

from .v2_ast_vals import walk, const_names, lit_values, int_lits, names, dotted

def expr_const_text(expr):
    """Best-effort symbolic rendering for CONST expressions."""
    if not isinstance(expr, dict):
        return str(expr)
    k = expr.get("node")
    if k == "ConstRef":
        return str(expr.get("name"))
    if k == "Lit":
        return str(expr.get("value"))
    if k == "Name":
        return str(expr.get("id"))
    if k == "BinOp":
        return f"({expr_const_text(expr.get('lhs'))}{expr.get('op')}" \
               f"{expr_const_text(expr.get('rhs'))})"
    if k == "UnOp":
        return f"{expr.get('op')}{expr_const_text(expr.get('operand'))}"
    if k == "Paren":
        return expr_const_text(expr.get("expr"))
    if k == "Field":
        return dotted(expr) or "?"
    if k == "Call":
        args = ",".join(expr_const_text(a) for a in expr.get("args", ()))
        return f"{expr_const_text(expr.get('callee'))}({args})"
    if k == "Invoke":
        args = ",".join(expr_const_text(a) for a in expr.get("args", ()))
        return f"{expr_const_text(expr.get('obj'))}:{expr.get('method')}({args})"
    return f"<{k}>"


def _call_record(node, args, span):
    callee = node.get("callee")
    if isinstance(callee, dict) and callee.get("node") == "Field":
        d = dotted(callee)
        if d and d.startswith("Duel."):
            return {"kind": "duel", "name": d[5:], "dotted": d,
                    "args": args, "node": node, "span": span}
        return {"kind": "func", "name": d or "?", "dotted": d,
                "args": args, "node": node, "span": span}
    d = dotted(callee)
    if d:
        return {"kind": "func", "name": d, "dotted": d, "args": args,
                "node": node, "span": span}
    return {"kind": "dynamic", "name": expr_const_text(callee),
            "dotted": None, "args": args, "node": node, "span": span}


def iter_calls(body):
    """Yield call/invoke records inside a FunctionDef body with step spans."""
    out = []

    def visit(node, span):
        if isinstance(node, list):
            for x in node:
                visit(x, span)
            return
        if not isinstance(node, dict):
            return
        sp = node.get("span", span)
        k = node.get("node")
        if k == "Call":
            rec = _call_record(node, node.get("args", ()), sp)
            out.append(rec)
            visit(node.get("callee"), sp)
            visit(node.get("args"), sp)
            return
        if k == "Invoke":
            out.append({"kind": "method", "name": node.get("method"),
                        "dotted": None, "obj": node.get("obj"),
                        "args": node.get("args", ()), "node": node,
                        "span": sp})
            visit(node.get("obj"), sp)
            visit(node.get("args"), sp)
            return
        for key, v in node.items():
            if key in ("node", "span"):
                continue
            if isinstance(v, (dict, list)):
                visit(v, sp)

    visit(body, None)
    return out


def load_libs(conn):
    """Load non-card library functions (utility/procedure) by name."""
    libs = {}
    for row in conn.execute(
            "select path,json from v2_script where kind!='card'"):
        import json
        path, blob = row
        doc = json.loads(blob)
        for name, fn in (doc.get("functions") or {}).items():
            if isinstance(fn, dict) and fn.get("node") == "FunctionDef":
                libs.setdefault(name, fn)
                libs.setdefault(f"lib:{path}:{name}", fn)
    return libs


def _getid_aliases(doc, card_id):
    """Map GetID local names: table alias to itself, id/o to the card id."""
    aliases = {}
    cid = int(doc.get("card_id") or card_id or 0)
    for n in walk(doc.get("top_body")):
        if n.get("node") != "LocalAssign":
            continue
        vals = n.get("values") or []
        if vals and vals[0].get("node") == "Call" and \
                vals[0].get("callee", {}).get("node") == "Name" and \
                vals[0]["callee"].get("id") == "GetID":
            tg = [t.get("id") for t in n.get("targets") or ()
                  if t.get("node") == "Name"]
            if tg:
                aliases[tg[0]] = tg[0]
                for name in tg[1:3]:
                    aliases[name] = cid
    return aliases


def resolve_fn(ref, doc_funcs, lib_funcs, card_id=None):
    """Resolve a V2 handler reference or dotted call to a FunctionDef."""
    if not ref:
        return None
    ref = str(ref)
    if ref.startswith("fn/"):
        ref = ref[3:]
    if ref in doc_funcs:
        return doc_funcs[ref]
    if ref.startswith("aux."):
        cand = "Auxiliary." + ref[4:]
        if cand in lib_funcs:
            return lib_funcs[cand]
        if ref[4:] in lib_funcs:
            return lib_funcs[ref[4:]]
    if ref in lib_funcs:
        return lib_funcs[ref]
    if card_id is not None and ref.startswith("c%d." % int(card_id)):
        alt = "s." + ref.split(".", 1)[1]
        if alt in doc_funcs:
            return doc_funcs[alt]
    if ref.startswith("s.") and card_id is not None:
        alt = "c%d.%s" % (int(card_id), ref.split(".", 1)[1])
        if alt in doc_funcs:
            return doc_funcs[alt]
    # unqualified leaf inside local table
    if "." in ref:
        tail = ref.rsplit(".", 1)[1]
        for prefix in ("s.", "c%d." % int(card_id or 0)):
            if prefix + tail in doc_funcs:
                return doc_funcs[prefix + tail]
    return None


def is_aux_true(expr):
    return dotted(expr) in ("aux.TRUE", "Auxiliary.TRUE") or \
        (isinstance(expr, dict) and expr.get("node") == "Name"
         and expr.get("id") == "nil")
