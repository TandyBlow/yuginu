"""Small helpers used by plan operation matching."""
from .plan_model import card_count_codes, parse_label


def _parsed(choice):
    return parse_label(choice.get("label", ""))


def _cards_of(parsed, view):
    cards = parsed.get("cards") or []
    if cards:
        return cards
    return [{"code": c.get("code"), "loc": (c.get("info") or {}).get(
        "location"), "seq": (c.get("info") or {}).get("sequence")}
        for c in (view.get("cards") or []) if c]


def _same_code_multiset(a, b, ignore_seq=True):
    ca = card_count_codes(a)
    cb = card_count_codes(b)
    return ca == cb


def _loc_ok(a, b):
    if a is None or b is None:
        return True
    return int(a) == int(b)


def _choice_cards(choice):
    parsed = _parsed(choice)
    cards = _cards_of(parsed, choice)
    out = []
    for c in cards:
        out.append({"code": int(c.get("code", 0)),
                    "loc": c.get("loc", c.get("location")),
                    "seq": c.get("seq", c.get("sequence"))})
    return parsed, out


def _op_refs(op):
    return op.get("refs") or []


def _role_eligible(op):
    out = set()
    for r in _op_refs(op):
        role = r.get("role") or {}
        if role.get("any"):
            return None
        out |= {int(x) for x in (role.get("eligible") or [])}
    if not out:
        out |= {int(x) for x in (op.get("alt_codes") or [])}
    return out or None


def _protected_codes(pending_ops, after_op_id):
    prot = set()
    started = False
    for op in pending_ops:
        if op["op_id"] == after_op_id:
            started = True
            continue
        if not started:
            continue
        for r in _op_refs(op):
            if r.get("location") in (2, 1, 64) or r.get("hand_min_required"):
                prot.add(int(r["code"]))
            role = r.get("role") or {}
            for c in (role.get("eligible") or []):
                prot.add(int(c))
    return prot
