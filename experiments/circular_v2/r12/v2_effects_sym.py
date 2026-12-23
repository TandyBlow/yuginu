"""Symbolic code value helpers for V2 effects."""
from . import v2_ast as A


def _sym(expr, aliases):
    """Symbolic value for SetCode/SetCountLimit arguments."""
    if not isinstance(expr, dict):
        return expr
    k = expr.get("node")
    if k == "ConstRef":
        return expr.get("name")
    if k == "Lit":
        return expr.get("value")
    if k == "Name":
        return aliases.get(expr.get("id"), expr.get("id"))
    if k == "BinOp":
        lhs = _sym(expr.get("lhs"), aliases)
        rhs = _sym(expr.get("rhs"), aliases)
        if lhs == "EVENT_CUSTOM" and isinstance(rhs, int):
            return f"EVENT_CUSTOM:{rhs}"
        if expr.get("op") in ("+", "|") and isinstance(lhs, str) and \
                isinstance(rhs, int):
            return f"{lhs}+{rhs}"
        return f"{lhs}{expr.get('op')}{rhs}"
    return A.expr_const_text(expr)


def _code_values(args, aliases):
    out = []
    for a in args or ():
        if not isinstance(a, dict):
            continue
        k = a.get("node")
        if k == "ConstRef":
            out.append(a.get("name"))
        elif k == "BinOp" or k == "Paren":
            sym = _sym(a, aliases)
            out.append(sym)
            if not (isinstance(sym, str) and
                    (sym.startswith("EVENT_") or sym.startswith("PHASE_") or
                     sym.startswith("EFFECT_"))):
                out.extend(A.const_names(a))
        elif k in ("Lit", "Name"):
            out.append(_sym(a, aliases))
        else:
            out.extend(A.const_names(a))
    return out
