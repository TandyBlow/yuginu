"""Ranking of retrieval options by resource cost and uncertainty."""

def _rank_option(o):
    m = o.get("metrics") or {}
    return (
        not o.get("satisfied", True),
        1 if o.get("status") == "constraint" else 0,
        len(m.get("unresolved") or ()),
        sum(1 for n in (m.get("notes") or ()) if "approximate" in str(n)),
        0 if "self_card_provider" in (m.get("notes") or ()) else 1,
        sum(1 for n in (m.get("notes") or ())
            if str(n).startswith("unverified_predicate")),
        bool(m.get("opponent_specific_resource")),
        bool(m.get("opponent_deck_dep")),
        bool(m.get("opponent_action")),
        bool(m.get("opponent_choice")),
        len(m.get("hand_cards") or ()),
        int(m.get("normal_summons") or 0),
        int(m.get("special_summons") or 0),
        int(m.get("tributes") or 0),
        int(m.get("turns") or 1),
        int(o.get("depth") or 0),
        str((o.get("provider") or {}).get("card_id") or o.get("card_id") or ""),
        str((o.get("provider") or {}).get("effect_id") or ""),
    )
