"""Route P=(H,D,X,C,A,O,L,R), dominance/Pareto and E0-E5 equivalence."""
from experiments.circular_v2.r25101 import formal_key as FK

LOWER_AXES = ("opening_slots", "typed_slots", "fixed_opening_cards",
              "normal_used", "discard_count", "deck_component_cards",
              "extra_component_distinct", "lock_count", "external_steps")
HIGHER_AXES = ("hand_remaining", "field_count", "grave_count")


def _zsum(z):
    return int(sum((z or {}).values()))


def opening_slots(route):
    return list(route.get("opening_requirements") or ())


def route_resources(route):
    rv = route.get("resource_vector")
    if rv:
        return dict(rv)
    op = opening_slots(route)
    steps = route.get("steps") or ()
    fz = route.get("final_zones") or {}
    discards = sum(1 for s in steps if s.get("discard"))
    normals = sum(1 for s in steps if s.get("op") == "normal_summon")
    return {
        "opening_slots": len(op),
        "extra_opening_slots": max(0, len(op) - 1),
        "typed_slots": sum(1 for s in op if s.get("filter")),
        "fixed_opening_cards": sum(1 for s in op if s.get("card") is not None),
        "normal_used": bool(route.get("normal_used") or normals),
        "normal_summon_count": normals,
        "discard_count": discards,
        "deck_component_cards": int(sum((route.get("deck_req") or {}).values())),
        "deck_component_distinct": len(route.get("deck_req") or {}),
        "extra_component_distinct": len(route.get("extra_req") or {}),
        "hand_remaining": _zsum(fz.get("hand")),
        "field_count": _zsum(fz.get("field")),
        "grave_count": _zsum(fz.get("grave")),
        "banished_count": _zsum(fz.get("banished")),
        "lock_count": len(route.get("locks") or ()),
        "external_steps": sum(1 for s in steps if s.get("external")),
    }


def route_predicates(route):
    p = route.get("capability_predicates")
    if p:
        return set(p)
    out = set()
    fz = route.get("final_zones") or {}
    for z, tag in (("field", "field"), ("hand", "hand"), ("grave", "grave")):
        for cid, n in (fz.get(z) or {}).items():
            if int(n) > 0:
                out.add("%s:%d" % (tag, int(cid)))
    for cid, n in (route.get("extra_req") or {}).items():
        if int(n) > 0:
            out.add("extra_req:%d" % int(cid))
    for s in route.get("steps") or ():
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
    if not route.get("normal_used"):
        out.add("normal_available")
    return out


def board_predicates(preds):
    return {p for p in preds if p.startswith(("field:", "hand:", "grave:"))}


def action_predicates(preds):
    return {p for p in preds if p.startswith(("effect:", "summoned:",
                                               "searched:", "discarded:",
                                               "extra_req:"))}


def resource_axes(rv):
    return tuple(float(rv.get(k) or 0) for k in LOWER_AXES) + \
        tuple(-float(rv.get(k) or 0) for k in HIGHER_AXES)


def axis_diff(ra, rb):
    """Return axes where route a is worse/better than b."""
    a, b = route_resources(ra), route_resources(rb)
    worse, better = [], []
    for k in LOWER_AXES:
        va, vb = float(a.get(k) or 0), float(b.get(k) or 0)
        if va > vb:
            worse.append(k)
        elif va < vb:
            better.append(k)
    for k in HIGHER_AXES:
        va, vb = float(a.get(k) or 0), float(b.get(k) or 0)
        if va < vb:
            worse.append(k)
        elif va > vb:
            better.append(k)
    return {"worse": sorted(worse), "better": sorted(better)}


def dominates(a, b, cap_mode="superset"):
    """Strict dominance: b's capabilities preserved and resources no worse."""
    pa, pb = route_predicates(a), route_predicates(b)
    if cap_mode == "superset":
        if not pb.issubset(pa):
            return False
    elif cap_mode == "board":
        if not board_predicates(pb).issubset(board_predicates(pa)):
            return False
    d = axis_diff(a, b)
    return not d["worse"] and (bool(d["better"]) or pa != pb)


def pareto_front(routes, cap_mode="superset"):
    out, dominated = [], []
    for r in routes:
        if any(dominates(o, r, cap_mode) for o in routes if o is not r):
            dominated.append(r.get("route_id"))
        else:
            out.append(r)
    return {"front": out, "dominated_ids": dominated}


def equivalence_level(before, after):
    """Highest E0-E5 satisfied (E4 only when externally probed)."""
    fa, fb = before.get("final_zones") or {}, after.get("final_zones") or {}
    pa, pb = route_predicates(before), route_predicates(after)
    if fa == fb:
        return {"level": "E0", "ok": True, "reason": "final zones equal"}
    ba, bb = board_predicates(pa), board_predicates(pb)
    if ba == bb:
        return {"level": "E1", "ok": True,
                "reason": "field/hand/grave entity set equal"}
    if ba.issubset(bb):
        aa, ab = action_predicates(pa), action_predicates(pb)
        if aa == ab and ba.issubset(bb):
            if pa == pb:
                return {"level": "E3", "ok": True,
                        "reason": "same realized capability set"}
            return {"level": "E5", "ok": True,
                    "reason": "all capabilities retained plus new"}
        if aa.issubset(ab):
            return {"level": "E2", "ok": True,
                    "reason": "all original later capabilities executable"}
        return {"level": "E2", "ok": True,
                "reason": "board superset but action set differs"}
    missing = sorted(ba - bb)
    gained = sorted(bb - ba)
    return {"level": "NONE", "ok": False,
            "reason": "board capabilities missing: %s" % missing[:8],
            "missing": missing, "gained": gained}


def compare_routes(before, after):
    d = axis_diff(after, before)
    ev = equivalence_level(before, after)
    return {
        "before": before.get("route_id"), "after": after.get("route_id"),
        "before_resources": route_resources(before),
        "after_resources": route_resources(after),
        "axes_better": d["better"], "axes_worse": d["worse"],
        "dominates": dominates(after, before),
        "dominated_by": dominates(before, after),
        "equivalence": ev,
        "caps_gained": sorted(route_predicates(after) -
                              route_predicates(before)),
        "caps_lost": sorted(route_predicates(before) -
                            route_predicates(after)),
        "before_zones": before.get("final_zones"),
        "after_zones": after.get("final_zones"),
        "status": FK.VERIFIED if after.get("status") == FK.VERIFIED
        else (after.get("status") or FK.UNKNOWN),
    }
