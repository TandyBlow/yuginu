"""Unweighted resource summaries from field snapshots."""
from .card_data import FILLERS, NINE_NAMES

ZONE_NAMES = ("hand", "mzone", "szone", "grave", "removed", "extra")


def _cards(entries, with_overlays=False):
    out = []
    for e in entries:
        item = {"code": e[0], "sequence": e[1], "position": e[2]}
        if e[3]:
            item["disabled"] = True
        if with_overlays and e[4]:
            item["overlays"] = list(e[4])
        out.append(item)
    return out


def summarize(snap, initial_hand=5, initial_lp=8000):
    def zone(p, name):
        return snap[7 + 6 * p + ZONE_NAMES.index(name)]

    hand0 = zone(0, "hand")
    mz0 = zone(0, "mzone")
    field = _cards(mz0, True)
    szone = _cards(zone(0, "szone"))
    grave = [e[0] for e in zone(0, "grave")]
    removed = [e[0] for e in zone(0, "removed")]
    extra = [e[0] for e in zone(0, "extra")]
    opp_hand = zone(1, "hand")
    opp_mz = zone(1, "mzone")
    opp_sz = zone(1, "szone")
    opp_grave = [e[0] for e in zone(1, "grave")]
    opp_removed = [e[0] for e in zone(1, "removed")]
    materials = {}
    for e in field:
        if e.get("overlays"):
            materials[f"{e['code']}:{e['sequence']}"] = e["overlays"]
    return {
        "turn_player": snap[0], "turn_count": snap[1], "phase": snap[2],
        "lp": [snap[3], snap[4]], "lp_delta": [snap[3] - initial_lp, snap[4] - initial_lp],
        "deck_counts": [snap[5], snap[6]],
        "hand_net": len(hand0) - initial_hand,
        "hand": [e[0] for e in hand0],
        "hand_non_filler": [e[0] for e in hand0 if e[0] not in FILLERS],
        "field": field, "szone": szone, "grave": grave, "removed": removed,
        "extra_visible": extra, "materials": materials,
        "normal_summon_activity": snap[19][0],
        "opponent": {
            "hand": [e[0] for e in opp_hand],
            "mzone": _cards(opp_mz, True), "szone": _cards(opp_sz),
            "grave": opp_grave, "removed": opp_removed,
        },
        "combo_cards_on_field": [c["code"] for c in field if c["code"] in NINE_NAMES],
    }


def compact_state(snap):
    s = summarize(snap)
    return {
        "turn": [s["turn_player"], s["turn_count"], s["phase"]],
        "hand_net": s["hand_net"], "hand": s["hand"],
        "field": s["field"], "szone": s["szone"], "grave": s["grave"],
        "materials": s["materials"], "lp": s["lp"],
        "normal_summon_activity": s["normal_summon_activity"],
        "opponent": s["opponent"],
    }


def compact_delta(before, after):
    a, b = compact_state(before), compact_state(after)
    out = {}
    for key in ("turn", "hand_net", "hand", "field", "szone", "grave",
                "materials", "lp", "normal_summon_activity", "opponent"):
        if a[key] != b[key]:
            out[key] = b[key]
    return out


def diff_snapshots(before, after):
    a, b = summarize(before), summarize(after)
    changes = {}
    for key in ("turn_player", "turn_count", "phase", "lp", "hand_net",
                "normal_summon_activity"):
        if a[key] != b[key]:
            changes[key] = [a[key], b[key]]
    for key in ("field", "szone", "grave", "removed"):
        if a[key] != b[key]:
            changes[key] = {"before": a[key], "after": b[key]}
    if a["materials"] != b["materials"]:
        changes["materials"] = {"before": a["materials"], "after": b["materials"]}
    if a["opponent"] != b["opponent"]:
        changes["opponent"] = {"before": a["opponent"], "after": b["opponent"]}
    return changes


def board_signature(snap):
    """Full visible zones, deck order, activity counters, LP and turn state."""
    def z(i):
        def freeze(v):
            return tuple(freeze(x) for x in v) if isinstance(v, list) else v
        return tuple(freeze(e) for e in snap[i])
    return (tuple(snap[:7]) + tuple(z(i) for i in range(7, 19))
            + (tuple(snap[19]), z(20), tuple(tuple(x) for x in snap[21])))
