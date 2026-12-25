"""Recursive scan of Lua V2 AST filter expressions."""
from experiments.circular_v2.r12 import v2_ast as A

from . import filter_invoke as I


def empty():
    return {"type_groups": [], "race_groups": [], "attr_groups": [],
            "setcards": [], "codes": [], "not_codes": [], "abilities": [],
            "level_min": None, "level_max": None, "level_eq": None,
            "rank_min": None, "rank_max": None, "rank_eq": None,
            "link_min": None, "link_max": None, "link_eq": None,
            "attack_min": None, "attack_max": None,
            "defense_min": None, "defense_max": None,
            "tuner": None, "faceup": None, "locations": [],
            "seq_eq": None, "wrapped": None, "negated": [],
            "or_groups": [], "raw": [], "unmodeled": []}


def is_empty(f):
    if not f:
        return True
    if any(f.get(k) for k in (
            "type_groups", "race_groups", "attr_groups", "setcards", "codes",
            "not_codes", "abilities", "locations", "wrapped", "negated",
            "or_groups", "seq_eq")):
        return False
    return all(f.get(k) is None for k in (
        "level_min", "level_max", "level_eq", "rank_min", "rank_max",
        "rank_eq", "link_min", "link_max", "link_eq", "attack_min",
        "attack_max", "defense_min", "defense_max", "tuner", "faceup"))


def scan(node, f, neg=False, aliases=None, consts=None, depth=0):
    if depth > 10 or not isinstance(node, dict):
        return
    k = node.get("node")
    if k == "UnOp" and node.get("op") == "not":
        scan(node.get("operand"), f, True, aliases, consts, depth + 1)
        return
    if k == "BinOp":
        op = node.get("op")
        if op in ("<", "<=", ">", ">=", "==", "~="):
            lhs, rhs = node.get("lhs"), node.get("rhs")
            for a, b in ((lhs, rhs), (rhs, lhs)):
                if isinstance(a, dict) and a.get("node") == "Invoke" \
                        and a.get("method") in I.CMP_FIELDS:
                    I._cmp(f, I.CMP_FIELDS[a["method"]], op,
                           I.resolve_int(b, consts, aliases),
                           neg or op == "~=")
                elif isinstance(a, dict) and a.get("node") == "Invoke" \
                        and a.get("method") == "GetSequence" and op == "==":
                    v = I.resolve_int(b, consts, aliases)
                    if isinstance(v, int):
                        f["seq_eq"] = v
                        f["unmodeled"].append("sequence_filter")
            scan(lhs, f, neg, aliases, consts, depth + 1)
            scan(rhs, f, neg, aliases, consts, depth + 1)
            return
        if op == "and":
            scan(node.get("lhs"), f, neg, aliases, consts, depth + 1)
            scan(node.get("rhs"), f, neg, aliases, consts, depth + 1)
            return
        if op == "or":
            sub = empty()
            scan(node.get("lhs"), sub, neg, aliases, consts, depth + 1)
            scan(node.get("rhs"), sub, neg, aliases, consts, depth + 1)
            if not is_empty(sub):
                f["or_groups"].append(sub)
            return
    if k == "Invoke":
        obj, args = I.invoke(node, f, neg, aliases, consts)
        scan(obj, f, neg, aliases, consts, depth + 1)
        for a in args:
            scan(a, f, neg, aliases, consts, depth + 1)
        return
    if k == "Call":
        callee = node.get("callee") or {}
        cd = A.dotted(callee) or ""
        args = node.get("args") or ()
        if cd.endswith(("NonTuner", "Tuner")):
            f["wrapped"] = "nontuner" if cd.endswith("NonTuner") else "tuner"
            if args and isinstance(args[0], dict) \
                    and args[0].get("node") == "Field":
                inner = A.dotted(args[0]) or ""
                if inner.startswith("Card."):
                    I.invoke({"method": inner.split(".", 1)[1],
                              "args": list(args[1:])}, f, False, aliases, consts)
                    return
            for a in args:
                scan(a, f, False, aliases, consts, depth + 1)
            return
        if cd.endswith(("FilterBoolFunction", "TargetBoolFunction")):
            if args and isinstance(args[0], dict) \
                    and args[0].get("node") == "Field":
                inner = A.dotted(args[0]) or ""
                if inner.startswith("Card."):
                    I.invoke({"method": inner.split(".", 1)[1],
                              "args": list(args[1:])}, f, False, aliases, consts)
                    return
            for a in args:
                scan(a, f, False, aliases, consts, depth + 1)
            return
        if cd.endswith("ExceptThisCard"):
            for a in args:
                scan(a, f, False, aliases, consts, depth + 1)
            return
        if cd.endswith(("NOT", "Negate")):
            for a in args:
                scan(a, f, True, aliases, consts, depth + 1)
            return
        if cd.endswith("OR"):
            sub = empty()
            for a in args:
                scan(a, sub, False, aliases, consts, depth + 1)
            if not is_empty(sub):
                f["or_groups"].append(sub)
            return
        for a in args:
            scan(a, f, neg, aliases, consts, depth + 1)
        return
    for key, v in node.items():
        if key in ("node", "span"):
            continue
        if isinstance(v, dict):
            scan(v, f, neg, aliases, consts, depth + 1)
        elif isinstance(v, list):
            for x in v:
                scan(x, f, neg, aliases, consts, depth + 1)
