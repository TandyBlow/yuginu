"""Normalize duel_state inputs so the solver sees the target player as self."""


def _flip_spec(spec, player):
    spec = dict(spec)
    sp = int(spec.get("self_player", 0))
    if sp == player:
        spec["self_player"] = player
        return spec
    pairs = [("hand", "opp_hand", []), ("deck", "opp_deck", []),
             ("extra", "opp_extra", []), ("mzone", "opp_mzone", []),
             ("szone", "opp_szone", []), ("grave", "opp_grave", []),
             ("removed", "opp_removed", []), ("fzone", "opp_fzone", []),
             ("lp", "opp_lp", 8000), ("draw_count", "opp_draw_count", 0)]
    for a, b, default in pairs:
        va = spec.get(a, default)
        vb = spec.get(b, default)
        spec[a], spec[b] = vb, va
    spec["self_player"] = player
    return spec


def _extract(duel_state, player, prefix):
    if isinstance(duel_state, dict) and "spec" in duel_state:
        spec = dict(duel_state["spec"])
        if prefix is None:
            prefix = duel_state.get("prefix", [])
        if player is None:
            player = duel_state.get("player")
    else:
        spec = dict(duel_state)
        if prefix is None:
            prefix = spec.get("prefix", [])
    if player is None:
        player = int(spec.get("self_player", 0))
    return _flip_spec(spec, int(player)), int(player), list(prefix or [])
