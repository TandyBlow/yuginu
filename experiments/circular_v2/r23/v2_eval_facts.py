"""AST state/card normalization and location helpers."""
from . import identity as ID
from .v2_eval_store import _CACHE, _UNKNOWN, _num


def _binop(op, a, b):
    if a is _UNKNOWN or b is _UNKNOWN:
        if op == "and":
            if a is False or b is False:
                return False
            return _UNKNOWN
        if op == "or":
            if a is True or b is True:
                return True
            return _UNKNOWN
        return _UNKNOWN
    if op == "and":
        return bool(a) and bool(b)
    if op == "or":
        return bool(a) or bool(b)
    if op == "==":
        return a == b
    if op == "~=":
        return a != b
    if op == "<":
        return _num(a) and _num(b) and a < b
    if op == "<=":
        return _num(a) and _num(b) and a <= b
    if op == ">":
        return _num(a) and _num(b) and a > b
    if op == ">=":
        return _num(a) and _num(b) and a >= b
    if op == "+":
        return a + b if _num(a) and _num(b) else _UNKNOWN
    if op == "-":
        return a - b if _num(a) and _num(b) else _UNKNOWN
    if op == "*":
        return a * b if _num(a) and _num(b) else _UNKNOWN
    if op == "|":
        return a | b if _num(a) and _num(b) else _UNKNOWN
    if op == "&":
        return a & b if _num(a) and _num(b) else _UNKNOWN
    return _UNKNOWN


def _state_cards(items):
    """Normalize state field entries into identity objects."""
    out = []
    for x in items or ():
        if isinstance(x, dict) and x.get("identity"):
            out.append(x["identity"])
        elif isinstance(x, dict) and "code" in x:
            out.append(ID.identity(x["code"]))
        elif isinstance(x, int):
            out.append(ID.identity(x))
    return out


def _candidate_by_zone(ctx, owner, locs):
    st = ctx.state or {}
    side = "self" if owner == ctx.viewer else "opp"
    locs = set(locs or ())
    out = []
    if "LOCATION_MZONE" in locs or "LOCATION_ONFIELD" in locs:
        out += _state_cards((st.get("field") or {}).get(side, []))
    if "LOCATION_HAND" in locs:
        for c in (st.get("hand") or {}).get(side, []):
            out.append(ID.identity(c))
    if "LOCATION_GRAVE" in locs:
        for c in (st.get("grave") or {}).get(side, []):
            out.append(ID.identity(c))
    if "LOCATION_DECK" in locs:
        for c in (st.get("deck") or {}).get(side, []):
            out.append(ID.identity(c))
    if "LOCATION_EXTRA" in locs:
        for c in (st.get("extra") or {}).get(side, []):
            out.append(ID.identity(c))
    if "LOCATION_REMOVED" in locs:
        for c in (st.get("removed") or {}).get(side, []):
            out.append(ID.identity(c))
    return out


def _loc_bit(name):
    return {"LOCATION_HAND": 0x02, "LOCATION_MZONE": 0x04,
            "LOCATION_SZONE": 0x08, "LOCATION_GRAVE": 0x10,
            "LOCATION_REMOVED": 0x20, "LOCATION_DECK": 0x01,
            "LOCATION_EXTRA": 0x40, "LOCATION_ONFIELD": 0x0C,
            "LOCATION_FZONE": 0x100, "LOCATION_PZONE": 0x300}.get(name, 0)


_LOC_BY_BIT = {0x01: "LOCATION_DECK", 0x02: "LOCATION_HAND",
               0x04: "LOCATION_MZONE", 0x08: "LOCATION_SZONE",
               0x0C: "LOCATION_ONFIELD", 0x10: "LOCATION_GRAVE",
               0x20: "LOCATION_REMOVED", 0x40: "LOCATION_EXTRA",
               0x100: "LOCATION_FZONE"}


def _first_loc_bit(locs):
    for nm in locs or ():
        b = _loc_bit(nm)
        if b:
            return b
    return 0x04


def _names_for_bits(bits):
    if not _num(bits):
        return []
    out = []
    for b, nm in _LOC_BY_BIT.items():
        if bits & b:
            out.append(nm)
    if not out:
        out = ["LOCATION_MZONE", "LOCATION_HAND", "LOCATION_GRAVE",
               "LOCATION_DECK", "LOCATION_EXTRA", "LOCATION_REMOVED"]
    return out


def _as_card(ident, env, ctx, loc_bit=0, controler=None, faceup=True):
    return {"is_card": True, "ident": ident, "loc_bit": loc_bit,
            "controler": ctx.viewer if controler is None else controler,
            "faceup": faceup, "code": ident.get("code", 0)}
