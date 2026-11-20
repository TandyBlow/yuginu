"""Argument summaries and parameter positions; expressions remain in the V2 source."""


def summary(expr):
    """Compact display only; parameter Pointers carry the complete expression."""
    if not isinstance(expr, dict):
        return None
    node = expr.get("node")
    if node in ("Name", "ConstRef"):
        return expr.get("id", expr.get("name"))
    if node == "Lit":
        return repr(expr.get("value"))
    return None if node is None else f"<{node}>"


def expression_slots(args, fields):
    """Keep every declared field, but never point at an absent argument."""
    return {field: idx if idx < len(args) else None
            for field, idx in fields}
