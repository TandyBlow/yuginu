"""Expand a response prefix into a compact per-step resource trajectory."""
from .native_duel import DuelSession
from .replay import entry_to_choice, prompt_hash
from .resources import compact_delta, summarize
from .goals import check as check_goal
from .events import chain_activations
from .choice_filter import prompt_choices


def _key_events(events):
    out = []
    for e in events:
        k = e["kind"]
        if k == "chain_activate":
            out.append({"kind": k, "code": e["code"], "controller": e["controller"],
                        "location": e["location"], "sequence": e["sequence"],
                        "desc_code": e["desc_code"], "desc_index": e["desc_index"]})
        elif k in ("chain_negated", "chain_disabled", "pay_lp", "draw", "set",
                   "summoning", "spsummoning", "summoned", "spsummoned"):
            out.append(e)
    return out


def _interference(spec, before, after, events):
    a, b = summarize(before), summarize(after)
    oa, ob = a["opponent"], b["opponent"]
    neg = [e for e in events if e["kind"] in ("chain_negated", "chain_disabled")]
    opp_acts = [e for e in chain_activations(events) if e["controller"] == 1]
    return {
        "opponent_hand_before": oa["hand"], "opponent_hand_after": ob["hand"],
        "opponent_mzone_before": [c["code"] for c in oa["mzone"]],
        "opponent_mzone_after": [c["code"] for c in ob["mzone"]],
        "opponent_szone_before": [c["code"] for c in oa["szone"]],
        "opponent_szone_after": [c["code"] for c in ob["szone"]],
        "opponent_grave_before": oa["grave"], "opponent_grave_after": ob["grave"],
        "opponent_removed_after": ob["removed"],
        "opponent_activations": [
            {"code": e["code"], "desc_code": e["desc_code"],
             "desc_index": e["desc_index"], "location": e["location"],
             "sequence": e["sequence"]} for e in opp_acts],
        "negated_events": [
            {"kind": e["kind"], "payload": e.get("payload")} for e in neg],
    }


def _remaining(session, ev, final):
    out = {
        "chain_active": list(session.chain_active),
        "normal_summon_activity": final["normal_summon_activity"],
        "field": final["field"], "hand_non_filler": final["hand_non_filler"],
        "szone": final["szone"],
    }
    if ev["kind"] == "prompt":
        p = ev["prompt"]
        raw, err = prompt_choices(p)
        out.update(prompt=p["name"], player=p.get("player"))
        if err:
            out["choices_error"] = err
        else:
            out["engine_choices"] = [c["label"] for c in raw]
    return out


def trace_route(spec, mode, prefix, goal=None, corpus=None, root=None):
    session = DuelSession(spec, mode=mode, corpus=corpus, root=root)
    try:
        ev = session.advance()
        initial = session.snapshot()
        steps = []
        for idx, ent in enumerate(prefix):
            if ev["kind"] != "prompt":
                raise RuntimeError(f"route ended before step {idx}")
            p = ev["prompt"]
            if ent.get("pt") != p["name"] or ent.get("ph") != prompt_hash(p):
                raise RuntimeError(f"route prompt mismatch at step {idx}")
            before = session.snapshot()
            ev_mark = len(session.events)
            session.respond(entry_to_choice(ent))
            ev = session.advance()
            after = session.snapshot()
            steps.append({
                "step": idx + 1,
                "prompt": p["name"],
                "player": p.get("player"),
                "choice": ent.get("label"),
                "delta": compact_delta(before, after),
                "events": _key_events(session.events[ev_mark:]),
            })
        final_snap = session.snapshot()
        final = summarize(final_snap)
        goal_hit = check_goal(goal, final_snap, session, spec) if goal else None
        return {
            "steps": steps,
            "initial": summarize(initial),
            "final": final,
            "goal": goal_hit,
            "activated": chain_activations(session.events),
            "interference": _interference(spec, initial, final_snap, session.events),
            "remaining": _remaining(session, ev, final),
            "events_count": len(session.events),
            "mode": mode,
            "script_fallbacks": sorted(session.fallback_scripts),
        }
    finally:
        session.close()
