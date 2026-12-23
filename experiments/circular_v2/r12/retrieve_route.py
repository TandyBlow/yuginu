"""Route construction helpers: option picking, ranking and flags."""


def _pick_options(opts, per):
    """Pick up to per options, diversifying by provider card/assumption."""
    if len(opts) <= per:
        return list(opts)
    picked, seen = [], set()
    for o in opts:
        p = o.get("provider") or {}
        k = p.get("card_id") or o.get("assumption") or o.get("status")
        if k in seen:
            continue
        seen.add(k)
        picked.append(o)
        if len(picked) >= per:
            return picked
    for o in opts:
        if o not in picked:
            picked.append(o)
            if len(picked) >= per:
                break
    return picked[:per]


def _choice_brief(opt):
    m = opt.get("metrics") or {}
    return {
        "status": opt.get("status"), "assumption": opt.get("assumption"),
        "provider": opt.get("provider"), "transform": opt.get("transform"),
        "depth": opt.get("depth"),
        "notes": list(m.get("notes") or [])[:8],
        "hand_cards": list(m.get("hand_cards") or []),
        "normal_summons": int(m.get("normal_summons") or 0),
        "special_summons": int(m.get("special_summons") or 0),
        "tributes": int(m.get("tributes") or 0),
        "turns": int(m.get("turns") or 1),
        "unresolved": list(opt.get("unresolved") or []),
    }


def _route_rank(route):
    m = route.get("metrics") or {}
    return (
        not route.get("satisfied", True),
        len(m.get("unresolved") or ()),
        len(route.get("approximations") or ()),
        sum(1 for n in (m.get("notes") or ())
            if str(n).startswith("unverified_predicate")),
        bool(m.get("opponent_specific_resource")),
        bool(m.get("opponent_deck_dep")),
        bool(m.get("opponent_action")),
        bool(m.get("opponent_choice")),
        bool(m.get("requires_opponent_field")),
        len(m.get("hand_cards") or ()),
        int(m.get("normal_summons") or 0),
        int(m.get("special_summons") or 0),
        int(m.get("tributes") or 0),
        int(m.get("turns") or 1),
        int(route.get("depth") or 0),
        tuple(route.get("providers") or ()),
    )


def _route_flags(route, effect_routes):
    m = route.get("metrics") or {}
    notes = m.get("notes") or []
    has_transform = bool(route.get("has_transform")) or any(
        str(x).startswith("transform:") for x in notes)
    trap_notes = [n for n in notes if n in (
        "trap_same_turn", "trap_from_hand", "set_available_same_turn")]
    # E1: opportunity exists (satisfied event option)
    e1 = bool(route.get("satisfied"))
    # E2: our side proactively creates the opportunity
    e2 = e1 and (has_transform or any(
        (r.get("chosen") or {}).get("status") == "transform"
        for r in route.get("requirements") or ()))
    e3 = e2 and not (m.get("opponent_deck_dep") or
                     m.get("opponent_specific_resource"))
    e4 = e3 and not m.get("opponent_choice") and not m.get("opponent_action")
    e5 = False
    if e2 and route.get("satisfied"):
        if trap_notes:
            e5 = True
        same = [x for x in effect_routes
                if x.get("providers") == route.get("providers")]
        if len(same) > 1:
            base_max_turns = max(int((x.get("metrics") or {}).get("turns") or 1)
                                 for x in same)
            base_max_hand = max(len((x.get("metrics") or {}).get("hand_cards")
                                    or ()) for x in same)
            if int(m.get("turns") or 1) < base_max_turns or \
                    len(m.get("hand_cards") or ()) < base_max_hand:
                e5 = True
    return {"E1_opportunity": e1, "E2_own_proactive": e2,
            "E3_no_opponent_deck_dep": e3, "E4_no_opponent_choice": e4,
            "E5_resource_or_turn_reduction": e5,
            "has_transform": has_transform, "trap_enablers": trap_notes}
