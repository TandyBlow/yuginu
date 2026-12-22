"""Anti-天救龙 experiment on the real engine and discovered route."""
import json

from .core import ensure_results, write_json
from .fulfillment_common import state_summary
from .tianjiulong_extra import (TJ, avoidance_probes, load_baseline,
                                probability_section)
from .tianjiulong_replay import (_choose_reveal, _has_tj, _label_code,
                                 replay_to_window)
from .tianjiulong_window import activate_at_window


def enumerate_windows(baseline, root, corpus):
    drv, windows, info = replay_to_window(
        baseline["prefix"], baseline["spec"], None, root, corpus,
        decline_all=True)
    try:
        if drv.ev["kind"] == "prompt" and \
                drv.ev["prompt"].get("player") == drv.self_player:
            drv.end_to_opp_main()
        snap = drv.session.snapshot2()
        return {"replay": info, "windows": [
            {"step": w["step"], "prompt": w["prompt"], "labels": w["labels"]}
            for w in windows], "baseline_end_state": state_summary(snap),
            "windows_count": len(windows)}
    finally:
        drv.close()


def _metrics(state):
    if not state:
        return {}
    field = [e["code"] for e in state.get("our_field", ())]
    szone = state.get("our_szone", ())
    return {
        "field_plus_szone_count": len(field) + len(szone),
        "field_monster_count": len(field),
        "has_5559570": 5559570 in field,
        "has_24092792": 24092792 in szone,
        "opponent_tj_on_field": any(
            e["code"] == TJ for e in state.get("opp_field", ())),
    }


def _conditional(scenarios, no_tj_metrics, avoid, p5):
    avoid_state = (avoid[-1].get("state") or {}) if avoid else {}
    avoid_metrics = _metrics(avoid_state)
    out = {}
    for rec in scenarios:
        m = rec.get("metrics_after_replan") or {}
        for key in ("field_plus_szone_count", "has_5559570", "has_24092792"):
            a = float(no_tj_metrics.get(key, 0))
            b = float(m.get(key, 0))
            av = avoid_metrics.get(key)
            entry = {"no_tj": a, "tj": b, "p5": p5,
                     "expected_at_p5": (1 - p5) * a + p5 * b,
                     "avoidance": av,
                     "threshold_p_where_expected_lt_avoidance": None}
            if isinstance(av, (int, float)) and a != b:
                t = (a - av) / (a - b)
                if 0 <= t < 1:
                    entry["threshold_p_where_expected_lt_avoidance"] = t
            out[f"w{rec['window_step']}_k{rec['reveal_count']}_{key}"] = entry
    return out


def run_tianjiulong(root, corpus, windows_to_test=None,
                    reveal_counts=(1, 2, 3, 4, 5), replan_nodes=50):
    baseline = load_baseline(root)
    win_info = enumerate_windows(baseline, root, corpus)
    steps = [w["step"] for w in win_info["windows"]]
    if windows_to_test is not None:
        steps = [s for s in steps if s in set(windows_to_test)]
    scenarios = []
    for step in steps:
        for k in reveal_counts:
            rec = activate_at_window(baseline, step, k, root, corpus,
                                     replan_nodes=replan_nodes)
            if rec.get("replan", {}).get("best_state"):
                rec["metrics_after_replan"] = _metrics(
                    rec["replan"]["best_state"])
            else:
                rec["metrics_after_replan"] = _metrics(rec.get("post_state"))
            scenarios.append(rec)
            print(f"[TJ] window={step} reveal={k} "
                  f"replan_terms={rec.get('replan', {}).get('terminals')} "
                  f"metrics={rec.get('metrics_after_replan')}")
    probs = probability_section(baseline["elf"])
    avoid = avoidance_probes(root, corpus)
    p5 = probs["p_5"]
    no_tj_metrics = _metrics(win_info["baseline_end_state"])
    out = {
        "schema": "r6_tianjiulong_v1",
        "card": TJ, "baseline": {
            "source": baseline["source_run"],
            "prefix_sha256": baseline["prefix_sha256"],
            "prefix_len": len(baseline["prefix"]),
            "hand": baseline["spec"]["hand"],
            "windows": win_info["windows"],
            "no_tj_end_state": win_info["baseline_end_state"],
            "no_tj_metrics": no_tj_metrics,
        },
        "hold_and_wait": {
            "description": "same route; opponent declines every window",
            "windows_available": win_info["windows_count"],
            "end_state": win_info["baseline_end_state"],
            "same_as_no_tj": True,
        },
        "probabilities": probs,
        "scenarios": scenarios,
        "avoidance_probes": avoid,
        "conditional_expectations": _conditional(scenarios, no_tj_metrics,
                                                  avoid, p5),
        "hidden_information_note":
            "baseline route is public-info compliant; proactive avoidance probe "
            "uses actions whose activation location is not MZONE; full-info "
            "pressure test is the per-window reveal sweep, not a route switch "
            "before public reveal",
    }
    out["written"] = write_json(ensure_results() / "tianjiulong.json", out)
    return out


if __name__ == "__main__":
    from .card_overlay import make_overlay_corpus
    from .core import root_path
    root = root_path()
    corp = make_overlay_corpus(root=root)
    try:
        r = run_tianjiulong(root, corp)
        print(json.dumps({"windows": r["baseline"]["windows"],
                          "p5": r["probabilities"]["p_5"],
                          "scenarios": len(r["scenarios"]),
                          "written": r["written"]},
                         ensure_ascii=False, indent=1))
    finally:
        corp.close()
