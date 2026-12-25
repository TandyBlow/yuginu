"""Apply bound actions to abstract state."""
from . import bindings as B
from . import state as ST

_DEST = {"banish": "REMOVED", "send_to_grave": "GRAVE", "discard": "GRAVE",
         "release": "GRAVE", "return_to_deck": "DECK", "destroy": "GRAVE"}
_OP_DEST = {"search": "HAND", "to_hand": "HAND", "add_to_hand": "HAND",
            "send_to_grave": "GRAVE", "discard": "GRAVE", "destroy": "GRAVE",
            "banish": "REMOVED", "to_deck": "DECK", "special_summon": "MZONE"}
_EV = {"GRAVE": "EVENT_TO_GRAVE", "HAND": "EVENT_TO_HAND", "REMOVED":
       "EVENT_REMOVE", "DECK": "EVENT_TO_DECK"}


def _remove(ns, zone, cid):
    ent = ST.remove_one(ns, zone, cid)
    if zone == "MZONE" and ent and ent.get("mats"):
        for m in ent["mats"]:
            ST.add_to(ns, "GRAVE", m)
    return ent


def _source_zone(s, cid, action):
    for p in action.get("P") or ():
        if p.get("k") == "self_zone":
            for z in p.get("zones") or ():
                if ST.in_zone(s, cid, z):
                    return z
    for z in ("HAND", "MZONE", "GRAVE", "SZONE", "REMOVED", "EXTRA"):
        if ST.in_zone(s, cid, z):
            return z
    return None


def _pay(ns, cid, clause, choice, src):
    cost = clause.get("cost")
    if cost in ("banish_self", "send_self_to_grave"):
        z = (choice or {}).get("zone") or src
        if z is None or not ST.in_zone(ns, cid, z):
            return False
        _remove(ns, z, cid)
        if cost == "banish_self":
            ST.add_to(ns, "REMOVED", cid)
        else:
            ST.add_to(ns, "GRAVE", cid)
        return True
    if clause.get("self") and cost in ("release", "send_to_grave",
                                       "banish", "discard"):
        z = (choice or {}).get("zone") or src
        if z is None or not ST.in_zone(ns, cid, z):
            return False
        _remove(ns, z, cid)
        dest = _DEST.get(cost)
        if dest:
            ST.add_to(ns, dest, cid)
            if dest in _EV:
                ST.add_event(ns, _EV[dest], cid)
        return True
    if not choice:
        return False
    z = choice.get("zone")
    if z == "MATERIAL":
        for x in ns["mzone"]:
            if x["cid"] == cid and x.get("mats"):
                x["mats"].pop()
                return True
        return False
    if z == "COUNTER":
        for x in ns["mzone"]:
            if x["cid"] == cid and x.get("counters", 0) > 0:
                x["counters"] -= 1
                return True
        return False
    if not ST.in_zone(ns, choice["cid"], z):
        return False
    _remove(ns, z, choice["cid"])
    dest = _DEST.get(cost or "")
    if dest:
        ST.add_to(ns, dest, choice["cid"])
        if dest in _EV:
            ST.add_event(ns, _EV[dest], choice["cid"])
    return True


def _place(ns, cid, dest, **kw):
    ST.add_to(ns, dest, cid, **kw)
    if dest in _EV:
        ST.add_event(ns, _EV[dest], cid)
    if dest == "MZONE":
        ST.add_event(ns, "EVENT_SPSUMMON_SUCCESS", cid)
        ST.add_event(ns, "EVENT_SPSUMMON", cid)


def _pick(ns, clause, action, cid, choice):
    if clause.get("self"):
        return int(cid)
    if choice is not None:
        return int(choice)
    zones = clause.get("from") or []
    filt = clause.get("filter") or {}
    for z in zones:
        for c in ST.zones_of(ns, z, "self"):
            if c != cid and B.matches(c, filt):
                return c
    return None


def _move_choice(ns, clause, action, cid, choice):
    op = clause.get("op")
    src = cid
    if clause.get("self") or op == "special_summon" and clause.get("self"):
        src = cid
    if op == "place_field":
        z = "DECK" if ST.zones_of(ns, "DECK", "self") else "HAND"
        c = choice if choice is not None else _pick(
            ns, dict(clause, **{"from": [z]}), action, cid, None)
        if c is None or not ST.in_zone(ns, c, z):
            return None
        _remove(ns, z, c)
        ST.add_to(ns, "FZONE", c)
        return c
    if op == "draw":
        z = "DECK"
        c = choice if choice is not None else _pick(
            ns, dict(clause, **{"from": [z]}), action, cid, None)
        if c is None:
            return None
        _remove(ns, z, c)
        ST.add_to(ns, "HAND", c)
        return c
    froms = clause.get("from") or []
    if not froms:
        froms = [_source_zone(ns, cid, action) or "HAND"]
    c = _pick(ns, dict(clause, **{"from": froms}), action, cid, choice)
    if c is None:
        return None
    fz = next((z for z in froms if ST.in_zone(ns, c, z)), None)
    if fz is None:
        return None
    _remove(ns, fz, c)
    dest = _OP_DEST.get(op, "HAND")
    if op == "special_summon":
        _place(ns, c, "MZONE")
    else:
        _place(ns, c, dest)
    return c


def apply(s, action, binding, choices=None):
    """Return (new_state, info) or (None, reason)."""
    from . import procedural as PR
    choices = choices or {}
    cid = int(action["card"])
    ns = ST.clone(s)
    src = _source_zone(s, cid, action)
    if src is None:
        return None, "source_absent"
    kind = action["kind"]
    if kind == "hand_self_summon":
        _remove(ns, src, cid)
        _place(ns, cid, "MZONE")
    elif kind in ("activate", "spell_activate", "trap_activate") and src == "SZONE":
        _remove(ns, src, cid)
        ST.add_to(ns, "GRAVE", cid)
    for i, c in enumerate(action.get("C") or ()):
        cc = (binding.get("c_") or [None] * (i + 1))[i] if binding else None
        if not _pay(ns, cid, c, cc, src):
            return None, "cost_failed:%s" % c.get("cost")
    if PR.handler_for(action):
        ok, info = PR.apply_effect(ns, action, binding, choices)
        if not ok:
            return None, info
    elif kind != "hand_self_summon":
        for i, e in enumerate(action.get("E") or ()):
            if e.get("k") != "move":
                continue
            c = _move_choice(ns, e, action, cid, choices.get(i))
            if c is None and not e.get("optional"):
                return None, "move_failed:%s" % e.get("op")
    for p in action.get("P") or ():
        if p.get("k") == "count_limit":
            grp = p.get("group") or str(cid)
            ns["used"][grp] = ns["used"].get(grp, 0) + 1
    for t in action.get("T") or ():
        if t.get("k") == "produces_event" and t.get("event"):
            if t["event"] not in ("EVENT_SPSUMMON_SUCCESS", "EVENT_SPSUMMON"):
                ST.add_event(ns, t["event"], cid)
    ns["steps"].append({"action": action.get("id"), "card": cid,
                        "kind": kind})
    return ns, "ok"
