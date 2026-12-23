"""AST value/traversal helpers."""


def walk(node):
    """Yield every dict node in a V2 JSON subtree."""
    if isinstance(node, dict):
        yield node
        for v in node.values():
            if isinstance(v, (dict, list)):
                yield from walk(v)
    elif isinstance(node, list):
        for x in node:
            yield from walk(x)


def const_names(node):
    return [n.get("name") for n in walk(node)
            if n.get("node") == "ConstRef" and n.get("name")]


def lit_values(node):
    return [n.get("value") for n in walk(node) if n.get("node") == "Lit"]


def int_lits(node):
    return [v for v in lit_values(node)
            if isinstance(v, int) and not isinstance(v, bool)]


def names(node):
    return [n.get("id") for n in walk(node)
            if n.get("node") == "Name" and n.get("id")]


def dotted(expr):
    """Render Name/Field chains as a dotted symbol; else None."""
    if not isinstance(expr, dict):
        return None
    kind = expr.get("node")
    if kind == "Name":
        return expr.get("id")
    if kind == "Field":
        base = dotted(expr.get("obj"))
        return f"{base}.{expr.get('name')}" if base else None
    return None
