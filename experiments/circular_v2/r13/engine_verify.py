"""Run a plan in the engine, optionally replay, and evaluate L0-L6."""
import copy

from .engine_driver import run_plan
from .engine_levels import evaluate_levels


def _act_sig(rec):
    return [(a.get("prompt"), a.get("player"), a.get("label"))
            for a in rec.get("actions") or ()]


def _ev_sig(rec):
    return [(e.get("kind"), e.get("code"), e.get("controller"),
             str(e.get("from")), str(e.get("to")))
            for e in rec.get("events_full") or ()]


def verify_plan(plan, replay=True, keep_record=False, **kwargs):
    rec = run_plan(plan, **kwargs)
    replay_ok, replay_diff = None, None
    if replay:
        rec2 = run_plan(plan, **kwargs)
        same_act = _act_sig(rec) == _act_sig(rec2)
        same_ev = _ev_sig(rec) == _ev_sig(rec2)
        same_fin = rec.get("final") == rec2.get("final")
        replay_ok = bool(same_act and same_ev and same_fin)
        replay_diff = None if replay_ok else {
            "actions_equal": same_act, "events_equal": same_ev,
            "final_equal": same_fin}
    lv = evaluate_levels(plan, rec, replay_ok=replay_ok,
                         replay_diff=replay_diff)
    out = {"verification": lv}
    if keep_record:
        out["record"] = rec
        out["replay_actions_equal"] = (replay_ok if replay else None)
    return out


def compact_record(rec):
    """Strip bulky raw fields while keeping evidence for reports."""
    keep = ("spec", "actions", "events_full", "policy", "final",
            "final_raw_zones", "prompt_count", "st", "legal_observed")
    out = {k: copy.deepcopy(rec.get(k)) for k in keep if k in rec}
    out["step_snaps"] = [
        {"i": x["i"], "label": x["label"], "chain": x["snap"]["chain"],
         "lp": x["snap"]["lp"],
         "opp_hand": len(x["snap"]["zones"]["1"]["hand"]),
         "opp_mzone": [e["code"] for e in x["snap"]["zones"]["1"]["mzone"]],
         "our_mzone": [e["code"] for e in x["snap"]["zones"]["0"]["mzone"]],
         "our_szone": [e["code"] for e in x["snap"]["zones"]["0"]["szone"]],
         "our_grave": [e["code"] for e in x["snap"]["zones"]["0"]["grave"]]}
        for x in rec.get("step_snaps") or ()]
    return out
