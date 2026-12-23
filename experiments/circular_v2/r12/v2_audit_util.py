"""Audit helpers."""


def _nonempty_filter(f):
    if not f:
        return False
    for k, v in f.items():
        if k in ("type_groups", "race_groups", "attr_groups", "setcards",
                 "codes", "not_codes", "abilities", "negated", "locations",
                 "raw"):
            if v:
                return True
        elif k.endswith(("_min", "_max", "_eq")):
            if v is not None:
                return True
        elif k in ("tuner", "faceup") and v is not None:
            return True
    return False


def handler_roles(eff):
    out = []
    for r in ("condition", "cost", "target", "operation", "value"):
        if (eff.get("handlers") or {}).get(r):
            out.append(r)
    return out
