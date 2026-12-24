"""Canonical state signatures, deduplication and dominance compression."""


def _inst_sig(inst, turn):
    ident = inst.get("ident") or {}
    flags = ident.get("flags") or {}
    set_turn = inst.get("set_turn")
    ready = bool(inst.get("ready_same_turn")) or (
        set_turn is not None and set_turn < turn)
    return (
        int(inst.get("cid") or 0),
        ident.get("name_key") or ident.get("name") or "",
        ident.get("level") or 0,
        ident.get("rank") or 0,
        ident.get("link") or 0,
        int(ident.get("atk") or 0),
        bool(inst.get("token")),
        bool(inst.get("faceup")),
        bool(inst.get("origin_extra")),
        inst.get("prov") or "",
        set_turn,
        ready,
        int(inst.get("mat_count") or 0),
        int(inst.get("enter_turn") or 0),
        bool(flags.get("extra_deck")),
        bool(flags.get("tuner")),
        ident.get("attr_id") or 0,
        ident.get("race_id") or 0,
    )


def _zone_sig(zone, turn):
    return tuple(sorted(_inst_sig(x, turn) for x in zone or ()))


def _tracked_cids(state):
    out = []
    for key in ("fetched", "deck_sent"):
        for uid in state.flags.get(key) or ():
            cid = None
            for z in ("hand", "mzone", "emz", "szone", "fzone", "pzone",
                      "grave", "removed"):
                for x in getattr(state, z):
                    if x.get("uid") == uid:
                        cid = x.get("cid")
                        break
                if cid is not None:
                    break
            out.append((key, cid if cid is not None else uid))
    return tuple(sorted(out))


def canon_sig(s):
    """State identity including provenance, readiness, material count and locks."""
    turn = s.turn
    z = {name: _zone_sig(getattr(s, name), turn)
         for name in ("hand", "mzone", "emz", "szone", "fzone", "pzone",
                      "grave", "removed")}
    deck = tuple(sorted((c, n) for c, n in s.deck.items() if n > 0))
    extra = tuple(sorted((c, n) for c, n in s.extra.items() if n > 0))
    opp = tuple(_zone_sig(s.opp.get(k) or (), turn)
                for k in ("mzone", "szone", "grave", "removed", "hand"))
    opp_deck = tuple(sorted((c, n) for c, n in (s.opp.get("deck") or {}).items()
                            if n > 0))
    locks = tuple(sorted(
        (lk.get("kind"), lk.get("code"), lk.get("fn_name") or "",
         lk.get("card"), lk.get("effect"), bool(lk.get("resolved_on_action")))
        for lk in s.locks))
    flags = (
        tuple(sorted(s.flags.get("extra_summoned") or ())),
        tuple(sorted(s.flags.get("extra_normal_effects") or 0
                     if isinstance(s.flags.get("extra_normal_effects"), list)
                     else [s.flags.get("extra_normal_effects") or 0])),
        int(s.flags.get("trap_same_turn_effects") or 0),
        int(s.flags.get("static_extra_normal_used") or 0),
        int(s.flags.get("tribute_summons") or 0),
        _tracked_cids(s),
    )
    pending = tuple(sorted(
        (p.get("cid"), p.get("eid"), p.get("event_type"),
         p.get("inst_uid"))
        for p in (s.pending or ())))
    return (
        z["hand"], z["mzone"], z["emz"], z["szone"], z["fzone"],
        z["pzone"], z["grave"], z["removed"], deck, extra,
        s.normal_used, s.extra_normal, tuple(sorted(s.hopt)), locks,
        s.drawn, s.lp, opp, opp_deck, flags, pending,
    )


def resource_vec(s):
    return {
        "board": len(s.mzone) + len(s.emz),
        "hand": len(s.hand),
        "szone": len(s.szone),
        "fzone": len(s.fzone),
        "grave": len(s.grave),
        "removed": len(s.removed),
        "deck": sum(s.deck.values()),
        "extra": sum(s.extra.values()),
        "normal_slots": max(0, 1 - s.normal_used) + s.extra_normal,
        "lp": s.lp,
    }


def dominates(a, b):
    """a resource-dominates b (same board/hand/deck-ish composition superset)."""
    va, vb = resource_vec(a), resource_vec(b)
    keys = ("board", "hand", "szone", "fzone", "grave", "removed",
            "normal_slots")
    if any(va[k] < vb[k] for k in keys):
        return False
    # must keep at least all of b's field/hand/szone cards (by cid)
    def cids(s):
        return [x["cid"] for x in s.mzone + s.emz + s.hand + s.szone]
    ca, cb = cids(a), cids(b)
    for c in set(cb):
        if ca.count(c) < cb.count(c):
            return False
    if va["lp"] < vb["lp"]:
        return False
    return va != vb


def pareto_filter(states):
    """Return kept state indices after simple pairwise dominance compression."""
    kept = []
    for i, s in enumerate(states):
        if any(dominates(k, s) for k in kept):
            continue
        kept = [k for k in kept if not dominates(s, k)]
        kept.append(s)
    return kept
