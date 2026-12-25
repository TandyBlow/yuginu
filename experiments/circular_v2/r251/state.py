"""Concrete abstract duel state for R25.1 forward/backward planning."""
from collections import Counter


def new_state(deck, hand, opp=None, turn=1, lp=8000, opp_lp=8000):
    main = Counter(int(x) for x in deck.get("main") or ())
    handc = Counter(int(x) for x in hand)
    if any(handc[c] > main[c] for c in handc):
        raise ValueError("hand not in deck")
    extra = Counter(int(x) for x in deck.get("extra") or ())
    return {
        "hand": handc, "deck": main - handc, "extra": extra,
        "grave": Counter(), "removed": Counter(),
        "mzone": [], "szone": [], "fzone": [],
        "normal_used": False, "turn": int(turn),
        "used": {}, "events": Counter(), "opp_events": Counter(),
        "lp": int(lp), "opp_lp": int(opp_lp),
        "opp": dict(opp or {"hand": 5, "mzone": 0, "szone": 0, "grave": 0}),
        "restrictions": [], "steps": [], "assumptions": [],
    }


def clone(s):
    c = {
        "hand": s["hand"].copy(), "deck": s["deck"].copy(),
        "extra": s["extra"].copy(), "grave": s["grave"].copy(),
        "removed": s["removed"].copy(),
        "mzone": [dict(x) for x in s["mzone"]],
        "szone": [dict(x) for x in s["szone"]],
        "fzone": [dict(x) for x in s["fzone"]],
        "normal_used": s["normal_used"], "turn": s["turn"],
        "used": dict(s["used"]), "events": s["events"].copy(),
        "opp_events": s["opp_events"].copy(),
        "lp": s["lp"], "opp_lp": s["opp_lp"], "opp": dict(s["opp"]),
        "restrictions": [dict(x) for x in s["restrictions"]],
        "steps": list(s["steps"]), "assumptions": list(s["assumptions"]),
    }
    return c


def take(counter, cid, n=1):
    counter[cid] -= n
    if counter[cid] <= 0:
        del counter[cid]


def field_n(s):
    return len(s["mzone"])


def back_n(s):
    return len(s["szone"])


def _z(c):
    return tuple(sorted((k, v) for k, v in c.items() if v))


def sig(s):
    return (_z(s["hand"]), _z(s["deck"]), _z(s["extra"]), _z(s["grave"]),
            _z(s["removed"]),
            tuple(sorted((x["cid"], bool(x.get("emz")), bool(x.get("normal")),
                          len(x.get("mats") or ()))
                         for x in s["mzone"])),
            tuple(sorted((x["cid"], x.get("set_turn")) for x in s["szone"])),
            tuple(sorted(x["cid"] for x in s["fzone"])),
            s["normal_used"], s["turn"], tuple(sorted(s["used"].items())),
            tuple(sorted(s["events"].items())),
            tuple(sorted(s["opp"].items())),
            s["lp"], s["opp_lp"])


def zones_of(s, zone, owner="self"):
    if owner == "opponent":
        return []
    if zone == "HAND":
        return [cid for cid, n in s["hand"].items() for _ in range(n)]
    if zone == "DECK":
        return [cid for cid, n in s["deck"].items() for _ in range(n)]
    if zone == "EXTRA":
        return [cid for cid, n in s["extra"].items() for _ in range(n)]
    if zone == "GRAVE":
        return [cid for cid, n in s["grave"].items() for _ in range(n)]
    if zone == "REMOVED":
        return [cid for cid, n in s["removed"].items() for _ in range(n)]
    if zone == "MZONE":
        return [x["cid"] for x in s["mzone"]]
    if zone == "SZONE":
        return [x["cid"] for x in s["szone"]]
    if zone == "FZONE":
        return [x["cid"] for x in s["fzone"]]
    if zone == "ONFIELD":
        return [x["cid"] for x in s["mzone"]] + [x["cid"] for x in s["szone"]] \
            + [x["cid"] for x in s["fzone"]]
    return []


def in_zone(s, cid, zone):
    return cid in zones_of(s, zone)


def remove_one(s, zone, cid):
    if zone == "HAND":
        take(s["hand"], cid)
    elif zone == "DECK":
        take(s["deck"], cid)
    elif zone == "EXTRA":
        take(s["extra"], cid)
    elif zone == "GRAVE":
        take(s["grave"], cid)
    elif zone == "REMOVED":
        take(s["removed"], cid)
    elif zone == "MZONE":
        for i, x in enumerate(s["mzone"]):
            if x["cid"] == cid:
                return s["mzone"].pop(i)
    elif zone == "SZONE":
        for i, x in enumerate(s["szone"]):
            if x["cid"] == cid:
                return s["szone"].pop(i)
    elif zone == "FZONE":
        for i, x in enumerate(s["fzone"]):
            if x["cid"] == cid:
                return s["fzone"].pop(i)
    elif zone == "ONFIELD":
        for z in ("MZONE", "SZONE", "FZONE"):
            ent = remove_one(s, z, cid)
            if ent is not None:
                return ent
    return None


def add_to(s, zone, cid, **kw):
    if zone == "HAND":
        s["hand"][cid] += 1
    elif zone == "DECK":
        s["deck"][cid] += 1
    elif zone == "EXTRA":
        s["extra"][cid] += 1
    elif zone == "GRAVE":
        s["grave"][cid] += 1
    elif zone == "REMOVED":
        s["removed"][cid] += 1
    elif zone == "MZONE":
        e = {"cid": cid, "emz": False, "mats": []}
        e.update(kw)
        s["mzone"].append(e)
    elif zone == "SZONE":
        e = {"cid": cid, "set_turn": None}
        e.update(kw)
        s["szone"].append(e)
    elif zone == "FZONE":
        s["fzone"].append({"cid": cid})


def add_event(s, event, cid="*", n=1, side="self"):
    key = "%s:%s" % (event, cid)
    (s["events"] if side == "self" else s["opp_events"])[key] += n


def has_event(s, event, cid=None, side="self"):
    ev = s["events"] if side == "self" else s["opp_events"]
    if ev.get(event + ":*"):
        return True
    if cid is not None and ev.get("%s:%s" % (event, cid)):
        return True
    if cid is None:
        return any(k.startswith(event + ":") for k in ev)
    return False
