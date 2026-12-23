"""Assemble the R13 diagnosis JSON report."""
from .diagnose_answers import build_answers
from .diagnose_overview import ablation_rows, frozen_overview
from .diagnose_scenarios import build_scenarios
from .diagnose_trace import KNOWN


def _goal(trace, effect_id, prefix):
    for et in trace.get("effect_traces") or []:
        if et.get("effect_id") != effect_id:
            continue
        for g in et.get("goals") or []:
            if str(g.get("goal_key") or "").startswith(prefix):
                return g
    return {}


def _hits(g, cid):
    return (g.get("known_positions") or {}).get(str(cid), {}).get("hits") or []


def _best(hits, pred=None):
    xs = [h for h in hits if pred is None or pred(h)]
    return min(xs, key=lambda h: h["rank_index"]) if xs else None


def _short(h):
    if not h:
        return None
    return {k: h.get(k) for k in ("rank_index", "kept", "status", "provider_card", "provider_effect", "transform_card", "transform_effect", "unverified", "rank_key") if k in h}


def build_report(frozen, freeze, per_card, base, ablations):
    trace = {"effect_traces": base["effect_traces"]}
    g1 = _goal(trace, "e1", "event:")
    g2 = _goal(trace, "e2", "event:")
    g3 = _goal(trace, "e3", "event:")
    h1 = _hits(g1, 41420027)
    h3_ice = _hits(g3, 79473793)
    h3_dl = _hits(g3, 47297616)
    ice_best = _best(h3_ice)
    ice_force_e1 = _best(h3_ice, lambda h: h.get("transform_card") == 31036355 and h.get("transform_effect") == "e1")
    dl_best = _best(h3_dl)
    frozen_ov = frozen_overview(frozen)
    scenarios = build_scenarios(frozen_ov, g1, g2, g3, g1.get("picked") or [], g3.get("picked") or [], h1, h3_ice, ice_best, ice_force_e1, dl_best, _short)
    rows = ablation_rows(ablations)
    answers, summary_zh = build_answers(frozen_ov, g1, g2, g3, ice_best, ice_force_e1, dl_best, g3.get("picked") or [], rows)
    return {
        "target_card_id": 36458063,
        "frozen_config": (freeze or {}).get("config"),
        "frozen_at": (freeze or {}).get("frozen_at"),
        "per_card": per_card,
        "frozen_r12_analysis": frozen_ov,
        "baseline_instrumentation": {
            "summary": base["summary"], "effect_traces": base["effect_traces"],
            "note": "fresh rerun of frozen config with instrumentation; compare summary with frozen_r12_analysis",
        },
        "scenarios": scenarios,
        "gap_categories": {
            "A_target_self_actor_binding_missing": ["A", "D"],
            "A_time_chain_order_missing": ["A", "D"],
            "B_max_options_and_per_goal_truncation": ["B"],
            "C_ranking_and_distinct_provider_pruning": ["C"],
            "D_chain_info_event_reason_faceup_extraction": ["D"],
            "E_preplaced_directed_initial_state": ["E"],
        },
        "ablation_results": rows,
        "answers": answers,
        "summary_zh": summary_zh,
    }
