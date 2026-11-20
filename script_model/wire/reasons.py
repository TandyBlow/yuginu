"""REASON source-argument facts; symbolic syntax only, without evaluation."""
from .actions import identity

SLOTS = {"DESTROY": 1, "DRAW": 2, "LP_DAMAGE": 2, "LP_RECOVER": 2,
         "SEARCH": 2, "SEND_TO_GY": 1, "BANISH": 2,
         "SEND_TO_HAND": 2, "SEND_TO_DECK": 3}


def _kind(node):
    if not (isinstance(node, dict) and isinstance(node.get("node"), str)
            and node["node"]):
        raise ValueError("reason_not_node")
    if node["node"] == "ConstRef" and not (
            isinstance(node.get("name"), str) and node["name"]):
        raise ValueError("reason_constref_without_name")
    return node["node"]


def _walk(node, ptr, terms, operators):
    """Return first preorder blocker, or None. Opaque subtrees are not opened."""
    kind = _kind(node)
    if kind == "ConstRef":
        terms.append({"name": node["name"], "ptr": ptr})
        return None
    if kind == "BinOp":
        op = node.get("op")
        if not (isinstance(op, str) and op):
            raise ValueError("reason_binop_without_op")
        _kind(node.get("lhs"))
        _kind(node.get("rhs"))
        if op not in ("+", "|"):
            return "unsupported_operator", ptr
        operators.append({"op": op, "ptr": ptr})
        left = _walk(node["lhs"], ptr + "/lhs", terms, operators)
        if left is not None:
            return left
        return _walk(node["rhs"], ptr + "/rhs", terms, operators)
    if kind in ("Name", "Lit", "Field", "DynIndex"):
        return "non_const_leaf", ptr
    if kind in ("Call", "Invoke"):
        return "call_or_invoke", ptr
    if kind == "FuncLit":
        return "closure", ptr
    return "unsupported_node", ptr


def argument_facts(call, site, atom_type):
    """Classify declared argument after the caller has passed identity()."""
    args, idx = call["args"], SLOTS[atom_type]
    syntax = {"form": "missing", "terms": [], "operators": [],
              "why": None, "opaque_at": None}
    if idx >= len(args):
        return {"value": None, "ptr": None, "lit": "missing"}, syntax, None
    node, ptr = args[idx], f"{site}/args/{idx}"
    kind = _kind(node)
    reason = {"value": node["name"] if kind == "ConstRef" else None,
              "ptr": ptr, "lit": "const" if kind == "ConstRef"
              else "non_literal"}
    blocker = _walk(node, ptr, syntax["terms"], syntax["operators"])
    if blocker is None:
        syntax["form"] = "const" if kind == "ConstRef" else "composition"
    else:
        syntax.update(form="opaque", terms=[], operators=[],
                      why=blocker[0], opaque_at=blocker[1])
    return reason, syntax, kind


def record_facts(script, record):
    """All twelve families pass the closed step-3 identity gate first."""
    atom, site = record["atom_type"], record["site"]
    call = identity(script, site, record.get("function"), atom)
    row = {key: record[key] for key in ("site", "atom_type", "function")}
    row.update(applicable=atom in SLOTS, reason=None, syntax=None)
    kind = None
    if row["applicable"]:
        row["reason"], row["syntax"], kind = argument_facts(call, site, atom)
    return row, kind
