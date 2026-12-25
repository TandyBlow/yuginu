"""Resource taxonomy and ledgers (R24 P0: resource representation).

Eight research classes: consumable, reusable_identity, state_condition,
mutually_exclusive, timing, convertible, potential, random.
"""
from experiments.circular_v2.r231.patch_locks import _normal_slots

RESOURCE_CLASSES = (
    "consumable", "reusable_identity", "state_condition",
    "mutually_exclusive", "timing", "convertible", "potential", "random",
)

_FILTER_KEYS = ("type_groups", "race_groups", "attr_groups", "setcards",
                "codes", "not_codes", "level_min", "level_max", "level_eq",
                "rank_eq", "link_eq", "attack_min", "attack_max",
                "defense_min", "defense_max", "tuner", "faceup", "negated",
                "abilities")


def filter_summary(filt):
    if not isinstance(filt, dict):
        return {}
    out = {}
    for k in _FILTER_KEYS:
        v = filt.get(k)
        if v:
            out[k] = v
    return out


def demand_resource(d):
    k = d.get("kind")
    if k is None:
        return {"type": "state_condition", "kind": k}
    f = filter_summary(d.get("filter"))
    base = {"kind": k, "zones": list(d.get("zones") or ()), "filter": f,
            "min_count": int(d.get("min_count") or 1)}
    if k in ("have_zone", "target_zone"):
        rtype = "reusable_identity" if f else "state_condition"
        return dict(base, type=rtype, consume=False,
                    exclude_self=bool(d.get("exclude_self")),
                    timing_sensitive=k == "target_zone")
    if k in ("consume_zone", "consume_self"):
        return dict(base, type="consumable", consume=True,
                    to=d.get("to") or "grave",
                    cost=d.get("cost"),
                    exclude_self=bool(d.get("exclude_self")),
                    mutually_exclusive=True, identity_specific=bool(f))
    if k == "cost_any":
        alts = [demand_resource(a) for a in d.get("alternatives") or ()]
        return dict(base, type="consumable", consume=True,
                    alternatives=alts, mutually_exclusive=True)
    if k == "pay_lp":
        return dict(base, type="consumable", consume=True,
                    amount=int(d.get("value") or 0))
    if k == "free_mzone":
        return dict(base, type="state_condition", capacity="mzone",
                    mutually_exclusive=True)
    if k == "field_empty":
        return dict(base, type="state_condition", timing_sensitive=True)
    if k in ("field_nonempty", "absent_zone"):
        return dict(base, type="state_condition", timing_sensitive=True)
    if k in ("trap_ready", "phase"):
        return dict(base, type="timing")
    return dict(base, type="state_condition")


def supply_resource(s):
    k = s.get("kind")
    rnd = bool(s.get("random")) or k == "draw"
    base = {"kind": k, "zones": list(s.get("zones") or ()),
            "count": int(s.get("count") or 1),
            "filter": filter_summary(s.get("filter")),
            "alt": s.get("alt"), "random": rnd,
            "same_turn": bool(s.get("same_turn"))}
    if k in ("self_summon", "summon", "tokens", "search", "to_hand"):
        rtype = "convertible"
    elif k == "send_to_grave":
        rtype = "potential"
    elif k == "draw":
        rtype = "random"
    elif k in ("destroy", "banish", "steal", "to_deck", "release",
               "discard_effect", "interaction", "utility", "recover",
               "position", "overlay", "equip", "place_field", "set"):
        rtype = "convertible"
    elif k == "extra_normal_summon":
        rtype = "convertible"
    elif k == "trap_same_turn":
        rtype = "timing"
    else:
        rtype = "convertible"
    return dict(base, type=rtype)


def state_capacities(state):
    """Current capacities: slots, zones, deck/extra counts, locks."""
    return {
        "normal_slots": int(_normal_slots(state)),
        "normal_used": int(state.normal_used),
        "extra_normal": int(state.extra_normal),
        "mzone_free": 5 - len(state.mzone),
        "emz_free": 1 - len(state.emz),
        "szone_free": 5 - len(state.szone),
        "fzone_free": 1 - len(state.fzone),
        "hand_count": len(state.hand),
        "grave_count": len(state.grave),
        "removed_count": len(state.removed),
        "deck_total": sum(state.deck.values()),
        "extra_total": sum(state.extra.values()),
        "hopt_used": sorted(state.hopt),
        "locks": sorted({lk.get("kind") for lk in state.locks}),
        "pending": len(state.pending or ()),
    }


def ledger(record):
    """Summarize resources consumed/produced along a record trace."""
    out = {"steps": [], "consumed_hand": [], "consumed_field": [],
           "consumed_deck": [], "consumed_extra": [],
           "produced_field": [], "produced_hand": [], "produced_grave": [],
           "locks_added": [], "random_events": [], "normal_used_delta": 0,
           "extra_normal_grants": 0, "tokens": 0}
    for i, st in enumerate(record.get("trace") or ()):
        d = st.get("diff") or {}
        act = st.get("action") or {}
        step = {"i": i, "action": act, "costs": [], "gains": []}
        for m in d.get("moved") or ():
            item = {"uid": m.get("uid"), "cid": m.get("cid"),
                    "from": m.get("from"), "to": m.get("to"),
                    "prov": m.get("prov")}
            if m.get("from") == "hand":
                out["consumed_hand"].append(item)
            if m.get("from") in ("mzone", "emz"):
                out["consumed_field"].append(item)
            if m.get("to") in ("mzone", "emz"):
                out["produced_field"].append(item)
            if m.get("to") == "hand":
                out["produced_hand"].append(item)
            if m.get("to") == "grave":
                out["produced_grave"].append(item)
            step["costs" if m.get("from") in (
                "hand", "mzone", "emz") and m.get("to") in (
                "grave", "removed", "deck") else "gains"].append(item)
        for n in d.get("new") or ():
            if not n.get("token") and n.get("to") in ("mzone", "emz"):
                out["produced_field"].append(
                    {"uid": n.get("uid"), "cid": n.get("cid"),
                     "prov": n.get("prov")})
        for c, delta in (d.get("deck_delta") or {}).items():
            if delta < 0:
                out["consumed_deck"].append({"cid": int(c),
                                             "n": -delta})
        for c, delta in (d.get("extra_delta") or {}).items():
            if delta < 0:
                out["consumed_extra"].append({"cid": int(c),
                                              "n": -delta})
        for lk in d.get("locks_added") or ():
            out["locks_added"].append(lk)
        if d.get("drawn_delta"):
            out["random_events"].append({"step": i,
                                         "draw": d["drawn_delta"]})
        out["normal_used_delta"] += int(d.get("normal_used_delta") or 0)
        out["extra_normal_grants"] += int(
            (d.get("flags") or {}).get("extra_normal_effects") or 0)
        out["tokens"] += sum(1 for x in d.get("new") or ()
                             if x.get("token"))
        out["steps"].append(step)
    return out
