"""Independent REASON rules: own slot table and iterative symbolic traversal.

Only the closed independent call-identity/RFC6901 utilities are reused.
No producer imports, evaluation, phase inference, or partial symbolic output.
"""
from verify_actions_mirror import identity, resolve

SLOTS = {"DESTROY": 1, "DRAW": 2, "LP_DAMAGE": 2, "LP_RECOVER": 2,
         "SEARCH": 2, "SEND_TO_GY": 1, "BANISH": 2,
         "SEND_TO_HAND": 2, "SEND_TO_DECK": 3}


def node_type(value):
    assert isinstance(value, dict), "reason node must be object"
    tag = value.get("node")
    assert isinstance(tag, str) and tag, "reason node tag"
    if tag == "ConstRef":
        assert isinstance(value.get("name"), str) and value["name"], \
            "reason constant name"
    return tag


def decompose(root, root_ptr):
    leaves, operators = [], []
    pending = [(root, root_ptr)]
    failure = None
    while pending:
        node, ptr = pending.pop()
        tag = node_type(node)
        if tag == "ConstRef":
            leaves.append({"name": node["name"], "ptr": ptr})
            continue
        if tag == "BinOp":
            op = node.get("op")
            assert isinstance(op, str) and op, "binary operator missing"
            node_type(node.get("lhs"))
            node_type(node.get("rhs"))
            if op in {"+", "|"}:
                operators.append({"op": op, "ptr": ptr})
                pending.append((node["rhs"], ptr + "/rhs"))
                pending.append((node["lhs"], ptr + "/lhs"))
                continue
            why = "unsupported_operator"
        elif tag in {"Name", "Lit", "Field", "DynIndex"}:
            why = "non_const_leaf"
        elif tag in {"Call", "Invoke"}:
            why = "call_or_invoke"
        elif tag == "FuncLit":
            why = "closure"
        else:
            why = "unsupported_node"
        failure = (why, ptr)
        break
    if failure:
        return {"form": "opaque", "terms": [], "operators": [],
                "why": failure[0], "opaque_at": failure[1]}
    return {"form": "const" if root["node"] == "ConstRef"
            else "composition", "terms": leaves, "operators": operators,
            "why": None, "opaque_at": None}


def facts(script, row):
    atom, site = row["atom_type"], row["site"]
    call = identity(script, site, row["function"], atom)
    if atom not in SLOTS:
        return None, None, None
    index = SLOTS[atom]
    if len(call["args"]) <= index:
        return {"value": None, "ptr": None, "lit": "missing"}, {
            "form": "missing", "terms": [], "operators": [],
            "why": None, "opaque_at": None}, None
    root = call["args"][index]
    kind = node_type(root)
    ptr = site + "/args/" + str(index)
    reason = {"value": root["name"] if kind == "ConstRef" else None,
              "ptr": ptr, "lit": "const" if kind == "ConstRef"
              else "non_literal"}
    return reason, decompose(root, ptr), kind
