"""Generic tactic representation T=(R,P,C,O,E,L,W,D) with explicit unknowns."""
import hashlib
import json
from collections import Counter

from .poolindex import EVENT_OF_OP

S_LEVELS = ("S0", "S1", "S2", "S3", "S4", "S5", "S6")
from .tactic_model_util import (EVENT_LABEL,  # noqa
    _action_event_names, _produced_events, evidence_level, from_action,
    summarize)


def from_plan(plan, slots_info=None, verification=None, source="r255",
              action_lookup=None):
    """T built from an r255 plan (and optional slot template / verification)."""
    from experiments.circular_v2.r256 import tactics_slots as TS
    si = slots_info or TS.slots_from_r255(plan)
    ver = verification or {}
    steps = plan.get("steps") or ()
    outcomes = plan.get("outcomes") or ()
    look = action_lookup or (lambda c, e: None)
    named, costs, listens, unknowns = [], [], set(), set()
    moves, payoffs, extra_targets = [], set(), []
    for s in steps:
        cid = s.get("card")
        if cid is not None:
            named.append({"cid": int(cid), "zone": "HAND_OR_FIELD",
                          "count": 1, "role": s.get("op")})
            act = look(int(cid), s.get("effect"))
            if act:
                listens.update(_action_event_names(act))
                unknowns.update(act.get("unmodeled") or ())
                if not act.get("moves") and s.get("op") in ("activate", "trigger"):
                    unknowns.add("action_without_moves")
        for c in s.get("costs") or ():
            costs.append({"kind": "step_cost", "cid": c.get("cid"),
                          "zone": str(c.get("zone") or "").upper(), "count": 1})
        for t in s.get("targets") or ():
            if t:
                moves.append({"op": "target", "target": int(t)})
    for o in outcomes:
        for mv in o.get("moves") or ():
            op = str(mv.get("op"))
            mv_c = {"op": op, "target": mv.get("target"), "from": mv.get("from"),
                    "to": mv.get("to")}
            moves.append(mv_c)
            if op not in ("discard_effect", "search"):
                payoffs.add(op)
            if mv.get("target") and str(mv.get("from") or "").upper() == "DECK":
                pass
    for p in plan.get("payoffs") or ():
        payoffs.add(str(p))
    for r in si.get("extra_required") or {}:
        extra_targets.append(int(r))
    for cid in si.get("required_main") or {}:
        named.append({"cid": int(cid), "zone": "DECK_REQUIRED", "count": 1,
                      "role": "deck_required"})
    ext = plan.get("external") or ()
    for e in ext:
        unknowns.add("external:" + str(e.get("kind")))
    produced = _produced_events(moves)
    h_init = [int(c) for c in (plan.get("hand_init") or ())]
    normal_n = sum(1 for s in steps if s.get("op") == "normal_summon")
    evidence = evidence_level(ver)
    t = {
        "id": None, "source": source, "evidence": evidence,
        "cards": {"hand": h_init, "named": sorted({int(c) for c in named_cids(
            si, steps)}), "trigger": [], "deck": sorted(
            int(c) for c in (si.get("deck_required") or {}))},
        "R": {"named": named, "normal_summons": normal_n,
              "hand_required": h_init,
              "deck_required": {str(k): int(v) for k, v in
                                (si.get("deck_required") or {}).items()},
              "extra_required": {str(k): int(v) for k, v in
                                 (si.get("extra_required") or {}).items()},
              "generic_cost": list(si.get("generic_cost") or []),
              "generic_deck_cost": list(si.get("generic_deck_cost") or [])},
        "P": {"conditions": sorted({c for e in ext for c in [e.get("kind")]} |
                                   {"opponent_play_required"} if ext else set()),
              "trigger": bool(any(s.get("op") == "trigger" for s in steps)),
              "tkind": "plan", "external": ext,
              "opponent_play_required": bool(ext),
              "scope": ["own_turn", "empty_initial_field",
                        "empty_initial_grave"]},
        "C": {"costs": costs, "normal_summons": normal_n,
              "hand_init": h_init},
        "O": {"moves": moves, "payoffs": sorted(payoffs),
              "deterministic_moves": sorted(p for p in payoffs if p != "draw"),
              "random_draw": "draw" in payoffs},
        "E": {"listens": sorted(listens), "produces": produced},
        "L": {"locks": [], "lock_status": "not_parsed"},
        "W": {"turn": "opponent" if any(
            e.get("kind") == "opponent_turn" for e in ext) else "own",
            "phase": "main", "speed": "plan",
            "chain_response": any("chain" in x for x in listens),
            "mandatory": False},
        "D": {"deck_targets": [{"op": m.get("op"), "target": m.get("target")}
                               for m in moves
                               if str(m.get("from") or "").upper() == "DECK"],
              "extra_targets": extra_targets,
              "material_requirements": []},
        "unknown": sorted(u for u in unknowns if u),
        "notes": {"h_init": h_init, "payoffs": sorted(payoffs),
                  "n_steps": len(steps)},
        "plan": plan, "slots_info": {
            "H": si.get("H"), "D": si.get("D"), "E": si.get("E"),
            "required_main": dict(si.get("required_main") or {}),
            "required_extra": dict(si.get("required_extra") or {})},
        "verification": ver,
    }
    t["id"] = tactic_id(t)
    return t


def named_cids(si, steps):
    out = []
    for z in ("H", "D", "E"):
        for s in si.get(z) or ():
            c = s.get("source_cid") if s.get("source_cid") is not None else s.get("cid")
            if c is not None:
                out.append(int(c))
    for s in steps:
        if s.get("card"):
            out.append(int(s["card"]))
    return out


def set_evidence(t, level):
    t["evidence"] = level
    t["id"] = tactic_id(t)
    return t


def tactic_id(t):
    key = {"R": t.get("R"), "O": t.get("O"), "E": t.get("E"),
           "W": t.get("W"), "cards": t.get("cards")}
    raw = json.dumps(key, sort_keys=True, ensure_ascii=False, default=str)
    return "t259-" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]


from .tactic_model_r256 import from_r256_tactic  # noqa
