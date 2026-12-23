"""Run independent R9 math/probability/scenario/counterfactual audit."""
import json
import platform
import sys
from pathlib import Path

from audit_r9_common import HERE, R9_RESULTS
from audit_r9_counterfactual import run_counterfactual
from audit_r9_goals import run_goals
from audit_r9_scenarios import run_scenarios


def main():
    goals = run_goals()
    scenarios = run_scenarios()
    counterfactual = run_counterfactual()
    out = {
        "schema": "r10_r9_math_audit_v1",
        "scope": {
            "worktree": str(HERE.parents[3]),
            "branch": "experiment/circular-v2-solver",
            "baseline_commit": "005095c",
            "r9_results": str(R9_RESULTS),
            "python": platform.python_version(),
            "read_only": "tracked files untouched; only files under "
                         "experiments/circular_v2/r10_results/audit written",
            "inspection_method": "Glob/Read and Python scripts (no grep/rg)",
        },
        "reproduction": {
            "working_dir": str(HERE.parents[3]),
            "env": "PYTHONIOENCODING=utf-8 PYTHONPATH=.",
            "commands": [
                "PYTHONIOENCODING=utf-8 PYTHONPATH=. python "
                "experiments/circular_v2/r10_results/audit/audit_r9_math_impl.py",
                "PYTHONIOENCODING=utf-8 PYTHONPATH=. python -m unittest "
                "experiments.circular_v2.tests.test_r9_math -v",
            ],
            "scripts": [
                str(HERE / "audit_r9_common.py"),
                str(HERE / "audit_r9_goal_meta.py"),
                str(HERE / "audit_r9_goals.py"),
                str(HERE / "audit_r9_scenario_eval.py"),
                str(HERE / "audit_r9_scenarios.py"),
                str(HERE / "audit_r9_edges.py"),
                str(HERE / "audit_r9_counterfactual.py"),
                str(HERE / "audit_r9_math_impl.py"),
            ],
        },
        "goal_coverage": goals,
        "scenarios_audit": scenarios,
        "counterfactual_audit": counterfactual,
        "code_locations": {
            "goal_grouping": "r9/library.py:29-50 (routes_by_goal[row.goal_name]); dedup key lines 36-39 omits extra_min",
            "goal_normalization": "r8/goalcheck.py:46-55 drops normal_used; :58-82 goal_missing/goal_holds ignore it; r9/solver.py:79 normalizes goal before solve; stored row goal loses normal_used",
            "goalcheck_double_summary": "r8/goalcheck.py:9-19 snapshot_summary expects raw zones; r9/solver.py:142 stores snapshot_summary as final_summary",
            "extra_min_ignored": "r9/probability.py:54-73 route_feasible has no extra_min; r9/probability_union.py:49-75 route_ok has no extra_min; r9/constraints.py:127 stores extra_min",
            "scenarios_active_choice": "r9/scenarios.py:52-57 any(_subhands) with :25-36 dedup; :77-86 labeled random; :8 hardcoded DENOM",
            "counterfactual_shortage": "r9/counterfactual.py:101-111 impossible conjunction; :161-165 unreachable_interval tautology; :91-99,:155-157 alt_recovery degeneracy; :9 hardcoded DENOM",
            "optimizer_cache": "r9/optimizer.py:19-34 coverage_key omits sig-empty cards/total deck size",
            "constraints_unknown_dead": "r9/constraints.py:132 `bool(runtime) and not generic and False`",
        },
        "headline": {
            "baseline_program_four_goals": {
                g: goals["reproduction_vs_optimization_json"]["program"][g]
                for g in ("full", "pair", "hana", "crystal")},
            "baseline_original_four_goals": {
                g: goals["reproduction_vs_optimization_json"]["original"][g]
                for g in ("full", "pair", "hana", "crystal")},
            "universal_board_program": {
                g: goals["universal_endboard_matching"]["variants"]
                ["board_include_nd"]["program"][g]
                for g in ("full", "pair", "hana", "crystal")},
            "universal_board_original": {
                g: goals["universal_endboard_matching"]["variants"]
                ["board_include_nd"]["original"][g]
                for g in ("full", "pair", "hana", "crystal")},
            "full_normal_used_program":
                goals["normal_used_audit"]["coverage_normal_required_include_nd"]["program"],
            "full_normal_used_original":
                goals["normal_used_audit"]["coverage_normal_required_include_nd"]["original"],
            "program_scenarios": {
                "recorded_s1_s2": [
                    scenarios["decks"]["program"]["recorded_checks"]["stored_s1_percent"],
                    scenarios["decks"]["program"]["recorded_checks"]["stored_s2_percent"]],
                "true_random_s1_s2": [
                    scenarios["decks"]["program"]["recomputed"]["random"]["1"]["percent"],
                    scenarios["decks"]["program"]["recomputed"]["random"]["2"]["percent"]],
                "adversarial_s1_s2": [
                    scenarios["decks"]["program"]["recomputed"]["adversarial"]["1"]["percent"],
                    scenarios["decks"]["program"]["recomputed"]["adversarial"]["2"]["percent"]],
            },
            "original_scenarios": {
                "recorded_s1_s2": [
                    scenarios["decks"]["original"]["recorded_checks"]["stored_s1_percent"],
                    scenarios["decks"]["original"]["recorded_checks"]["stored_s2_percent"]],
                "true_random_s1_s2": [
                    scenarios["decks"]["original"]["recomputed"]["random"]["1"]["percent"],
                    scenarios["decks"]["original"]["recomputed"]["random"]["2"]["percent"]],
                "adversarial_s1_s2": [
                    scenarios["decks"]["original"]["recomputed"]["adversarial"]["1"]["percent"],
                    scenarios["decks"]["original"]["recomputed"]["adversarial"]["2"]["percent"]],
            },
            "extra_min_original_affected": goals["extra_min_audit"]
            ["original_affected_coverage_before_after"],
        },
    }
    path = HERE / "r9_math_audit.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                    encoding="utf-8")
    return out, path


if __name__ == "__main__":
    res, path = main()
    print(json.dumps({"path": str(path),
                      "headline": res["headline"]}, ensure_ascii=False, indent=1))
