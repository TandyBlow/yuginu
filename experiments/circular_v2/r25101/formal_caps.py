"""Formal state capabilities and resource vectors."""
from experiments.circular_v2.r2510 import state as ST

def _act_roles(act):
    ops = {m.get("op") for m in act.get("moves") or ()}
    roles = set()
    if act.get("fusion"):
        roles.add("fusion")
    if ops & {"search", "to_hand"}:
        roles.add("search")
    if "send_to_grave" in ops:
        roles.add("dump")
    if ops & {"revive", "summon_deck", "summon_self", "special_summon_other"}:
        roles.add("summon")
    if ops & {"destroy", "banish", "to_deck", "release"}:
        roles.add("removal")
    if ops & {"discard", "discard_effect"}:
        roles.add("discard")
    if "draw" in ops:
        roles.add("draw")
    if act.get("tkind") in ("summon", "grave", "event"):
        roles.add("trigger")
    if act.get("tkind") is None:
        roles.add("active")
    return roles


def _card_roles(pool, cid, zone_filter=None):
    roles = set()
    for a in pool.feat(cid)["actions"]:
        if a.get("external") and zone_filter is None:
            continue
        if zone_filter and not any(z in (a.get("zones") or ())
                                   for z in zone_filter):
            continue
        roles |= _act_roles(a)
    return roles


def capabilities_formal(pool, st):
    fld, hand, grave = [], [], []
    for cid, n in sorted(st["field"].items()):
        f = pool.feat(cid)
        fld.append({"cid": int(cid), "name": f["name"], "count": int(n),
                    "extra": bool(f["extra"]),
                    "roles": sorted(_card_roles(pool, cid) |
                                    ({"extra_body"} if f["extra"] else set()))})
    for cid, n in sorted(st["hand"].items()):
        f = pool.feat(cid)
        roles = _card_roles(pool, cid, ("HAND",))
        if f["normal_summonable"]:
            roles.add("normal")
        if f["hand_self_special"]:
            roles.add("hand_self_special")
        hand.append({"cid": int(cid), "name": f["name"], "count": int(n),
                     "roles": sorted(roles)})
    for cid, n in sorted(st["grave"].items()):
        f = pool.feat(cid)
        roles = _card_roles(pool, cid, ("GRAVE", "MZONE", "ONFIELD"))
        for a in f["actions"]:
            if a.get("tkind") == "grave":
                roles.add("grave_trigger")
        grave.append({"cid": int(cid), "name": f["name"], "count": int(n),
                      "roles": sorted(roles)})
    steps = st.get("steps") or []
    extra_summons = sorted({int(s.get("target")) for s in steps
                            if s.get("op", "").endswith("_summon") and
                            s.get("target") is not None})
    return {
        "field": fld, "hand": hand, "grave": grave,
        "field_count": int(sum(st["field"].values())),
        "hand_count": int(sum(st["hand"].values())),
        "grave_count": int(sum(st["grave"].values())),
        "normal_used": bool(st["normal_used"]),
        "opening_slots": len(st["opening"]),
        "extra_req": {str(k): int(v) for k, v in st["extra_req"].items()},
        "deck_req": {str(k): int(v) for k, v in st["deck_req"].items()},
        "locks": [x.get("kind") for x in st.get("locks") or ()],
        "has_field_effect": any(x["roles"] for x in fld),
        "has_extra_body": any(x["extra"] for x in fld),
        "extra_summons": extra_summons,
    }


def resource_vector(pool, st):
    steps = st.get("steps") or []
    typed = sum(1 for s in st["opening"] if s.get("filter"))
    discards = sum(1 for s in steps if s.get("discard"))
    normals = sum(1 for s in steps if s.get("op") == "normal_summon")
    return {
        "opening_slots": len(st["opening"]),
        "extra_opening_slots": max(0, len(st["opening"]) - 1),
        "typed_slots": typed,
        "normal_used": bool(st["normal_used"] or normals),
        "normal_summon_count": normals,
        "discard_count": discards,
        "deck_component_cards": int(sum(st["deck_req"].values())),
        "deck_component_distinct": len(st["deck_req"]),
        "extra_component_distinct": len(st["extra_req"]),
        "hand_remaining": int(sum(st["hand"].values())),
        "field_count": int(sum(st["field"].values())),
        "grave_count": int(sum(st["grave"].values())),
        "banished_count": int(sum(st["banished"].values())),
        "lock_count": len(st.get("locks") or ()),
        "external_steps": sum(1 for s in steps
                              if s.get("op") == "activate" and
                              s.get("external")),
    }


def capability_predicates(pool, st):
    out = set()
    for cid in st["field"]:
        out.add("field:%d" % int(cid))
    for cid in st["hand"]:
        out.add("hand:%d" % int(cid))
    for cid in st["grave"]:
        out.add("grave:%d" % int(cid))
    for cid in st["extra_req"]:
        out.add("extra_req:%d" % int(cid))
    for s in st.get("steps") or ():
        if s.get("op", "").endswith("_summon") and s.get("target"):
            out.add("summoned:%d" % int(s["target"]))
        if s.get("op") in ("activate", "trigger") and s.get("card"):
            out.add("effect:%d:%s" % (int(s["card"]), s.get("effect")))
        for c in s.get("search") or ():
            if c is not None:
                out.add("searched:%d" % int(c))
        for c in s.get("discard") or ():
            if c is not None:
                out.add("discarded:%d" % int(c))
    if not st["normal_used"] and not any(
            s.get("op") == "normal_summon" for s in st.get("steps") or ()):
        out.add("normal_available")
    return sorted(out)
