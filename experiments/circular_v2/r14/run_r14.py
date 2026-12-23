"""Run the R14 experiment set, extra plots and a compact summary JSON."""
import json
import sys
import time
from pathlib import Path

from . import (common, counterexamples, effect_value, goal_compare,
               real_decks, verify_theory)


def _plot_race(goal_res, out_dir):
    flips = (goal_res.get("race_non_additivity") or {}).get("flip_examples") or []
    if not flips:
        return
    ex = flips[0]
    series = {"self_improve": [], "opp_delay": []}
    for row in ex.get("self_wins_at", []) + ex.get("opp_wins_at", []):
        series["self_improve"].append(
            (row["H"], row[f"delta_self_win_from_self_improve"]))
        series["opp_delay"].append(
            (row["H"], row[f"delta_self_win_from_opp_delay"]))
    for k in series:
        series[k] = sorted(series[k])
    common.write_svg_lines(out_dir / "goal_race_nonadditivity.svg",
                           "同一期望等待变化在不同 H 下的胜率增量（翻转反例）",
                           series, xlabel="预算 H", ylabel="ΔP(self win)")


def _plot_real(real_res, out_dir):
    series = {}
    z = real_res["zhanji"]["F_curve_route_db"]
    series["zhanji_any"] = [(r["h"], r["probability"]) for r in z]
    for name, rec in real_res["yaosheng"]["decks"].items():
        c = rec["goals"]["full"]["F_curve_h1_to_5"]
        series["yaosheng_%s_full" % name] = [(r["h"], r["probability"])
                                             for r in c]
    w = real_res["witch"]["variants"]["three_activators"]["math"]["F_curve"]
    series["witch_three_activators"] = [(r["h"], r["probability"]) for r in w]
    common.write_svg_lines(out_dir / "real_F_curves.svg",
                           "真实牌组/路线库 F(h)（斩机、耀圣 full、魔女路线）",
                           series, xlabel="初始手牌张数 h", ylabel="F(h)")


def _summary(results, times, out_dir):
    duel_path = out_dir / "duel_suite.json"
    duel = json.loads(duel_path.read_text(encoding="utf-8")) if duel_path.exists() else None
    out = {
        "schema": "r14_summary_v1",
        "timings_sec": times,
        "theory": {k: results["theory"].get(k) for k in ("n_checks", "passed", "failed")},
        "goal_compare": {
            "dominance": results["goal_compare"]["goal_suite"]["dominance"],
            "G5": {k: v["G5_lethal_this_turn_F3"]
                   for k, v in results["goal_compare"]["G5_lethal"].items()},
            "G6": {k: v["G6_survival_probability"]
                   for k, v in results["goal_compare"]["G6_survive_next_turn"].items()},
            "race_flips": results["goal_compare"]["race_non_additivity"]["horizon_flip_groups"],
        },
        "counterexamples": {
            "found": results["counterexamples"]["found_count"],
            "types": len(results["counterexamples"]["items"]),
        },
        "real_decks": {
            "zhanji_F5": results["real_decks"]["zhanji"]["F_curve_route_db"][4]["probability"],
            "yaosheng_full_F5": {
                k: v["goals"]["full"]["F_curve_h1_to_5"][4]["probability"]
                for k, v in results["real_decks"]["yaosheng"]["decks"].items()},
            "witch_F5": {
                k: v["math"]["F_curve"][5]["probability"]
                for k, v in results["real_decks"]["witch"]["variants"].items()},
            "witch_live_engine": {
                k: v.get("status") for k, v in
                results["real_decks"]["witch"]["live_engine_verification"].items()},
        },
        "duel_suite_present": bool(duel),
        "duel_decks": len(duel["results"]) if duel else 0,
        "duel_run": duel.get("run") if duel else None,
        "rss_mb_end": common.rss_mb(),
        "result_files": sorted(p.name for p in out_dir.glob("*")),
    }
    common.write_json(out_dir / "r14_summary.json", out)
    return out


def run_all(*, with_duel=False, out_dir=None, verbose=True):
    out_dir = common.ensure_dir(out_dir or common.OUT_DIR)
    times = {}
    t = time.perf_counter()
    results = {}
    results["theory"] = verify_theory.run(out_dir=out_dir, verbose=verbose)
    times["verify_theory"] = round(time.perf_counter() - t, 3)
    t = time.perf_counter()
    results["effect_value"] = effect_value.run(out_dir=out_dir, verbose=verbose)
    times["effect_value"] = round(time.perf_counter() - t, 3)
    t = time.perf_counter()
    results["goal_compare"] = goal_compare.run(out_dir=out_dir, verbose=verbose)
    times["goal_compare"] = round(time.perf_counter() - t, 3)
    duel_path = out_dir / "duel_suite.json"
    if with_duel or not duel_path.exists():
        from . import duel_metrics
        t = time.perf_counter()
        duel_metrics.run_suite(out_dir=out_dir, verbose=verbose)
        times["duel_suite"] = round(time.perf_counter() - t, 3)
    t = time.perf_counter()
    results["real_decks"] = real_decks.run(out_dir=out_dir, verbose=verbose)
    times["real_decks"] = round(time.perf_counter() - t, 3)
    t = time.perf_counter()
    results["counterexamples"] = counterexamples.run(out_dir=out_dir, verbose=verbose)
    times["counterexamples"] = round(time.perf_counter() - t, 3)
    _plot_race(results["goal_compare"], out_dir)
    _plot_real(results["real_decks"], out_dir)
    summary = _summary(results, times, out_dir)
    if verbose:
        print("R14 全流程完成:", times)
        print("summary:", json.dumps(summary["timings_sec"], ensure_ascii=False))
    return summary


if __name__ == "__main__":
    run_all(with_duel="--with-duel" in sys.argv)
