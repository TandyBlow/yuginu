"""Filter expression helpers."""

_ATTR_BITS = {"ATTRIBUTE_EARTH": 1, "ATTRIBUTE_WATER": 2, "ATTRIBUTE_FIRE": 4,
              "ATTRIBUTE_WIND": 8, "ATTRIBUTE_LIGHT": 16,
              "ATTRIBUTE_DARK": 32, "ATTRIBUTE_DIVINE": 64}


def _walk(node):
    if isinstance(node, dict):
        yield node
        for v in node.values():
            yield from _walk(v)
    elif isinstance(node, list):
        for v in node:
            yield from _walk(v)


def _const_bits(arg):
    if not isinstance(arg, dict):
        return 0, []
    if arg.get("node") == "ConstRef":
        nm = arg.get("name") or ""
        return _ATTR_BITS.get(nm, 0), [nm]
    if arg.get("node") == "BinOp" and arg.get("op") in ("+", "|"):
        b1, n1 = _const_bits(arg.get("lhs"))
        b2, n2 = _const_bits(arg.get("rhs"))
        return b1 | b2, n1 + n2
    return 0, []


def _empty_filter():
    return {"type_groups": [], "race_groups": [], "attr_groups": [],
            "setcards": [], "codes": [], "not_codes": [], "negated": [],
            "level_min": None, "level_max": None, "level_eq": None,
            "rank_min": None, "rank_max": None, "rank_eq": None,
            "link_min": None, "link_max": None, "link_eq": None,
            "attack_min": None, "attack_max": None, "attack_eq": None,
            "defense_min": None, "defense_max": None, "defense_eq": None,
            "tuner": None, "faceup": None, "locations": [], "abilities": [],
            "raw": []}


def _expr_to_filter(expr, f):
    if not isinstance(expr, dict):
        return
    nd = expr.get("node")
    if nd == "BinOp" and expr.get("op") == "and":
        _expr_to_filter(expr.get("lhs"), f)
        _expr_to_filter(expr.get("rhs"), f)
    elif nd == "BinOp" and expr.get("op") == "or":
        sub = _empty_filter()
        _expr_to_filter(expr.get("lhs"), sub)
        _expr_to_filter(expr.get("rhs"), sub)
        if sub["attr_groups"]:
            f["attr_groups"].extend(sub["attr_groups"])
        if sub["race_groups"]:
            f["race_groups"].extend(sub["race_groups"])
        if sub["type_groups"]:
            f["type_groups"].extend(sub["type_groups"])
        if sub["setcards"]:
            f["setcards"].extend(sub["setcards"])
    elif nd == "UnOp" and expr.get("op") == "not":
        op = expr.get("operand") or {}
        if op.get("node") == "Invoke" and op.get("method") == "IsFaceup":
            f["faceup"] = False
    elif nd == "Invoke":
        method = expr.get("method")
        args = expr.get("args") or []
        if method == "IsSetCard" and args:
            a = args[0]
            if a.get("node") == "Lit":
                f["setcards"].append(a.get("value"))
            else:
                bits, _ = _const_bits(a)
                if bits:
                    f["setcards"].append(bits)
        elif method == "IsType" and args:
            bits, names = _const_bits(args[0])
            if bits:
                f["type_groups"].append({"mask": bits, "names": names,
                                         "all": False})
        elif method == "IsRace" and args:
            bits, names = _const_bits(args[0])
            if bits:
                f["race_groups"].append({"bits": bits, "names": names})
        elif method == "IsAttribute" and args:
            bits, names = _const_bits(args[0])
            if bits:
                f["attr_groups"].append({"bits": bits, "names": names})
        elif method == "IsTuner":
            f["tuner"] = True
        elif method == "IsFaceup":
            f["faceup"] = True
        elif method == "IsLevel" and args and args[0].get("node") == "Lit":
            f["level_eq"] = args[0].get("value")


def _filter_from_fn(fn, doc, cid):
    if not isinstance(fn, dict):
        return None
    body = (fn.get("body") or {}).get("body") or []
    for st in body:
        if st.get("node") == "ReturnStep":
            for v in st.get("values") or []:
                f = _empty_filter()
                _expr_to_filter(v, f)
                if not all(f.get(k) in (None, [], False) for k in
                           ("type_groups", "race_groups", "attr_groups",
                            "setcards", "codes", "not_codes", "level_eq",
                            "level_min", "level_max", "tuner")):
                    return f
    return None
