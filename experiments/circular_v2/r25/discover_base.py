"""Shared abstract state helpers for generic terminal discovery."""
from collections import Counter


def init_state(deck, hand):
    main = Counter(int(x) for x in deck.get("main") or ())
    handc = Counter(int(x) for x in hand)
    if any(handc[c] > main[c] for c in handc):
        raise ValueError("hand not in deck")
    extra = Counter(int(x) for x in deck.get("extra") or ())
    return {"hand": handc, "deck": main - handc, "extra": extra,
            "field": Counter(), "backrow": Counter(), "grave": Counter(),
            "removed": Counter(), "normal_used": False, "used": set(),
            "steps": [], "assumptions": []}


def clone(s):
    return {"hand": s["hand"].copy(), "deck": s["deck"].copy(),
            "extra": s["extra"].copy(), "field": s["field"].copy(),
            "backrow": s["backrow"].copy(), "grave": s["grave"].copy(),
            "removed": s["removed"].copy(),
            "normal_used": s["normal_used"], "used": set(s["used"]),
            "steps": list(s["steps"]),
            "assumptions": list(s["assumptions"])}


def sig(s):
    def z(c):
        return tuple(sorted((k, v) for k, v in c.items() if v))
    return (z(s["hand"]), z(s["deck"]), z(s["extra"]), z(s["field"]),
            z(s["backrow"]), z(s["grave"]), z(s["removed"]),
            s["normal_used"], tuple(sorted(s["used"])))


def field_n(s):
    return sum(s["field"].values())


def back_n(s):
    return sum(s["backrow"].values())


def take(counter, cid):
    counter[cid] -= 1
    if counter[cid] <= 0:
        del counter[cid]


def cap_key(cid, cap):
    return "%d:%s:%s" % (cid, cap.effect_id, cap.kind)


def has_grave_cost(s, exclude=None):
    return any(c != exclude and n > 0 for c, n in s["hand"].items()) \
        or any(n > 0 for n in s["deck"].values())


def pay_gravecost(s, exclude=None):
    for cid in s["hand"]:
        if cid != exclude and s["hand"][cid] > 0:
            take(s["hand"], cid)
            s["grave"][cid] += 1
            return cid
    for cid in sorted(s["deck"]):
        if s["deck"][cid] > 0:
            take(s["deck"], cid)
            s["grave"][cid] += 1
            return cid
    return None
