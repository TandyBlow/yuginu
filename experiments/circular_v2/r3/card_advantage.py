"""Visible card-advantage accounting for extended engine snapshots."""

PHASE_END = 0x200
STABLE_PROMPTS = frozenset({"SELECT_IDLECMD", "SELECT_BATTLECMD"})
HORIZONS = {
    "own_mp_end": 1,
    "own_turn_end": 2,
    "opp_mp_end": 3,
    "opp_turn_end": 4,
    "next_own_turn": 5,
}
RANK_NAMES = {
    0: "initial",
    1: "own_main",
    2: "own_end",
    3: "opp_main",
    4: "opp_end",
    5: "next_own_turn",
}


def _zone_cards(snap, player, zone):
    return len(snap["zones"][str(player)].get(zone, ()))


def visible_ca(snap):
    self_m = _zone_cards(snap, 0, "mzone")
    self_s = _zone_cards(snap, 0, "szone")
    self_fz = _zone_cards(snap, 0, "fzone")
    opp_m = _zone_cards(snap, 1, "mzone")
    opp_s = _zone_cards(snap, 1, "szone")
    opp_fz = _zone_cards(snap, 1, "fzone")
    self_hand = _zone_cards(snap, 0, "hand")
    opp_hand = _zone_cards(snap, 1, "hand")
    self_field = self_m + self_s + self_fz
    opp_field = opp_m + opp_s + opp_fz
    return {
        "self_hand": self_hand,
        "self_mzone": self_m,
        "self_szone": self_s,
        "self_fzone": self_fz,
        "self_field": self_field,
        "opp_hand": opp_hand,
        "opp_mzone": opp_m,
        "opp_szone": opp_s,
        "opp_fzone": opp_fz,
        "opp_field": opp_field,
        "value": self_hand + self_field - opp_hand - opp_field,
    }


def ca_delta(initial, snap):
    a, b = visible_ca(initial), visible_ca(snap)
    out = {k: b[k] - a[k] for k in a}
    out["initial_value"] = a["value"]
    out["final_value"] = b["value"]
    return out


def field_codes(snap, player, include_fzone=True):
    z = snap["zones"][str(player)]
    out = [("mzone", c["code"]) for c in z.get("mzone", ())]
    out += [("szone", c["code"]) for c in z.get("szone", ())]
    if include_fzone:
        out += [("fzone", c["code"]) for c in z.get("fzone", ())]
    return out


def is_stable(prompt, chain_active):
    name = (prompt or {}).get("name")
    if name in STABLE_PROMPTS:
        return not chain_active
    if name == "SELECT_CHAIN":
        return not chain_active
    return False


def time_rank(snap):
    turn = snap["turn_count"]
    player = snap["turn_player"]
    phase = snap["phase"]
    if turn == 1 and player == 0:
        return 2 if phase == PHASE_END else 1
    if turn == 2 and player == 1:
        return 4 if phase == PHASE_END else 3
    if turn >= 3 and player == 0:
        return 5
    if turn >= 3:
        return 5
    return 0


def rank_label(rank):
    return RANK_NAMES.get(rank, str(rank))


def evaluate(snap, prompt, chain_active, initial=None):
    ca = visible_ca(snap)
    rec = {
        "value": ca["value"],
        "ca": ca,
        "stable": is_stable(prompt, chain_active),
        "rank": time_rank(snap),
        "turn": snap["turn_count"],
        "turn_player": snap["turn_player"],
        "phase": snap["phase"],
        "prompt": (prompt or {}).get("name"),
    }
    if initial is not None:
        rec["delta"] = ca_delta(initial, snap)
    return rec


def top_summary(states):
    if not states:
        return {}
    by_rank = {}
    for s in states:
        by_rank.setdefault(s["rank"], []).append(s["value"])
    return {
        "count": len(states),
        "max": max(s["value"] for s in states),
        "min": min(s["value"] for s in states),
        "by_rank": {rank: {"count": len(vals), "max": max(vals), "min": min(vals)}
                    for rank, vals in sorted(by_rank.items())},
    }
