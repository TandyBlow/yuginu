"""T from a single semantic action plus shared labels/helpers."""
import hashlib
from .poolindex import EVENT_OF_OP


EVENT_LABEL = {
    "TO_GRAVE": "to_grave", "SUMMON_SUCCESS": "summon",
    "SPSUMMON_SUCCESS": "special_summon", "DESTROYED": "destroy",
    "REMOVED": "banish", "SEARCHED": "search", "TO_HAND": "to_hand",
    "SSET": "set", "DRAW": "draw", "RELEASED": "release",
    "TO_DECK": "to_deck", "CHAINING": "chain", "SUMMON_NEGATED": "summon_negated",
    "SPSUMMON_NEGATED": "spsummon_negated", "CHAIN_NEGATED": "activation_negated",
    "LEAVE_FIELD": "leave_field", "BE_MATERIAL": "be_material",
}


def _speed_of(act):
    kind = str(act.get("kind") or "")
    if kind.startswith("counter"):
        return "counter_trap"
    if kind.startswith("quick") or kind.startswith("hand_self"):
        return "quick_ss2"
    if kind.startswith("trigger") or kind == "single":
        return "trigger_ss1"
    return "spell_speed_1"


def _action_event_names(act):
    out = []
    for ev in act.get("events") or ():
        out.append(EVENT_LABEL.get(str(ev), str(ev).lower()))
    for mv in act.get("moves") or ():
        for ev in EVENT_OF_OP.get(str(mv.get("op")), ()):
            out.append(EVENT_LABEL.get(ev, ev.lower()))
    return sorted(set(out))


def _produced_events(moves):
    out = []
    for mv in moves or ():
        for ev in EVENT_OF_OP.get(str(mv.get("op")), ()):
            out.append(ev)
        if mv.get("op") == "special_summon" and mv.get("self"):
            out += ["SUMMON_SUCCESS", "SPSUMMON_SUCCESS"]
    return sorted(set(out))


def from_action(cid, act, evidence="S0", source="semantic"):
    """T built from one normalized semantic action."""
    zones = [str(z).upper() for z in act.get("zones") or ()]
    unknown = list(act.get("unmodeled") or ())
    if act.get("external"):
        unknown.append("external:" + str(act.get("external")))
    costs = [{"kind": c.get("kind"), "zones": list(c.get("zones") or ()),
              "self": bool(c.get("self")), "count": int(c.get("count") or 1),
              "filter": c.get("filter") or {}}
             for c in act.get("costs") or ()]
    moves = [{"op": str(m.get("op")), "from": list(m.get("from") or ()),
              "to": list(m.get("to") or ()), "filter": m.get("filter") or {},
              "count": int(m.get("count") or 1)} for m in act.get("moves") or ()]
    deck_targets = [m for m in moves if "DECK" in [str(z).upper() for z in m["from"]]]
    listen = sorted({EVENT_LABEL.get(str(e), str(e).lower())
                     for e in (act.get("events") or ())})
    trigger = act.get("tkind") in ("grave", "summon", "event")
    t = {
        "id": None, "source": source, "evidence": evidence,
        "cards": {"hand": [int(cid)] if trigger and "HAND" in zones else [],
                  "trigger": [int(cid)] if trigger else [],
                  "named": [int(cid)]},
        "R": {"named": [{"cid": int(cid), "zone": zones[0] if zones else "?",
                         "count": 1, "role": "source"}],
              "normal_summons": 1 if "MZONE" in zones and not trigger else 0},
        "P": {"conditions": list(act.get("conditions") or ()),
              "trigger": bool(trigger), "tkind": act.get("tkind"),
              "self_trigger": bool(act.get("self_trigger")),
              "field_event": bool(act.get("field_event")),
              "external": act.get("external"),
              "opponent_play_required": bool(act.get("external"))},
        "C": {"costs": costs, "normal_summons": 0,
              "hopt": act.get("hopt"), "hopt_n": act.get("hopt_n")},
        "O": {"moves": moves, "payoffs": sorted({str(m["op"]) for m in moves}),
              "deterministic_moves": sorted({str(m["op"]) for m in moves
                                             if m["op"] != "draw"}),
              "random_draw": any(m["op"] == "draw" for m in moves)},
        "E": {"listens": listen, "produces": _produced_events(moves)},
        "L": {"locks": [], "lock_status": "not_parsed"},
        "W": {"turn": "opponent" if act.get("external") == "opponent_turn"
              else "own_or_opp", "phase": "any", "speed": _speed_of(act),
              "chain_response": trigger or str(act.get("kind")).startswith("quick"),
              "mandatory": "forced" in str(act.get("kind") or "")},
        "D": {"deck_targets": deck_targets, "extra_targets": [],
              "material_requirements": []},
        "unknown": sorted(set(unknown)),
        "notes": {"text": (act.get("text") or "")[:160],
                  "hopt_key": act.get("hopt")},
    }
    t["id"] = tactic_id(t)
    return t


def evidence_level(ver):
    if not ver:
        return "S3"
    if ver.get("counterfactual", {}).get("confirmed"):
        return "S5"
    if ver.get("ok"):
        return "S4"
    if ver.get("plan_ok") or ver.get("steps"):
        return "S3"
    return "S2"


def summarize(t):
    return {"id": t.get("id"), "source": t.get("source"),
            "evidence": t.get("evidence"),
            "hand": t.get("cards", {}).get("hand") or [],
            "named": t.get("cards", {}).get("named") or [],
            "payoffs": t.get("O", {}).get("payoffs") or [],
            "listens": t.get("E", {}).get("listens") or [],
            "produces": t.get("E", {}).get("produces") or [],
            "costs": len(t.get("C", {}).get("costs") or []),
            "normal_summons": t.get("C", {}).get("normal_summons", 0),
            "unknown": t.get("unknown") or []}
