"""Goal predicates over snapshots and activation events."""
from .card_data import CIRC, SIGMA, DIA, FACT, HEAT, RIBO, LAP, DDCROW
from .events import has_activation, negated_events
from .resources import summarize


def _overlays_at_lap(snap):
    for e in snap[7 + 1]:
        if e[0] == LAP:
            return set(e[4])
    return None


def _primary(s, snap, events):
    return (
        s["turn_player"] == 1 and s["turn_count"] >= 2
        and _overlays_at_lap(snap) == {CIRC, SIGMA, DIA}
        and has_activation(events, code=FACT)
    )


def _draw_after_activation(events, code, desc_code, player=0):
    seen = False
    for e in events:
        if (e["kind"] == "chain_activate" and e["code"] == code
                and e["desc_code"] == desc_code):
            seen = True
        elif seen and e["kind"] == "draw" and e["player"] == player and e["count"]:
            return True
    return False


def _negate_sequence(events):
    crow_at = negate_at = negated_at = None
    for idx, e in enumerate(events):
        if e["kind"] == "chain_activate" and e["code"] == DDCROW and crow_at is None:
            crow_at = idx
        elif (e["kind"] == "chain_activate" and e["code"] == LAP
              and e["desc_code"] == DIA and crow_at is not None and negate_at is None):
            negate_at = idx
        elif e["kind"] in ("chain_negated", "chain_disabled") and negate_at is not None:
            negated_at = idx
    return crow_at is not None and negate_at is not None and negated_at is not None


def check(goal, snap, session, spec):
    s = summarize(snap)
    ev = session.events
    settled = not session.chain_active
    primary = _primary(s, snap, ev)
    if goal == "primary":
        if primary and settled:
            return {"goal": goal, "turn": s["turn_count"],
                    "overlays": sorted(_overlays_at_lap(snap))}
        return None
    if goal == "keep_normal_summon":
        if primary and settled and s["normal_summon_activity"] == 0:
            return {"goal": goal, "turn": s["turn_count"],
                    "overlays": sorted(_overlays_at_lap(snap))}
        return None
    if goal == "heatsoul_draw":
        on_field = {c["code"] for c in s["field"]}
        if (primary and settled and HEAT in on_field and s["lp"][0] < 8000
                and _draw_after_activation(ev, HEAT, HEAT)):
            return {"goal": goal, "turn": s["turn_count"], "lp": s["lp"][0],
                    "hand_size": len(s["hand"]), "hand_net": s["hand_net"]}
        return None
    if goal == "ringribo":
        on_field = {c["code"] for c in s["field"]}
        if primary and settled and RIBO in on_field:
            return {"goal": goal, "turn": s["turn_count"],
                    "overlays": sorted(_overlays_at_lap(snap))}
        return None
    if goal == "opp_send":
        if not has_activation(ev, code=LAP, desc_code=LAP) or not settled:
            return None
        opp = s["opponent"]
        if (len(opp["mzone"]) == 0 and len(opp["szone"]) == 0
                and len(opp["hand"]) < len(spec["opp_hand"])
                and len(opp["grave"]) >= len(spec["opp_hand"])):
            return {"goal": goal, "opp_hand": opp["hand"], "opp_grave": opp["grave"]}
        return None
    if goal == "opp_negate":
        if not _negate_sequence(ev) or not settled:
            return None
        if not has_activation(ev, code=LAP, desc_code=DIA):
            return None
        if not negated_events(ev):
            return None
        if not has_activation(ev, code=DDCROW):
            return None
        if FACT in s["removed"]:
            return None
        opp = s["opponent"]
        return {"goal": goal, "default_negate_used": True,
                "opp_hand": opp["hand"], "opp_grave": opp["grave"],
                "opp_field": [c["code"] for c in opp["mzone"]] +
                              [c["code"] for c in opp["szone"]]}
    return None
