"""Reproduce Round-3 visible-CA, counterfactual, horizon and search experiments."""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from experiments.circular_v2.card_data import CIRC, SIGMA, FACT, DAL, HEAT, LAP
from experiments.circular_v2.native_duel import find_root
from experiments.circular_v2.scenarios import make_scenario
from experiments.circular_v2.r3.accounting import run_accounting
from experiments.circular_v2.r3.interference import run_interference
from experiments.circular_v2.r3.math_model import effect_table, joint_tables
from experiments.circular_v2.r3.flaws import run_flaws
from experiments.circular_v2.r3.ensemble import run_ensemble
from experiments.circular_v2.r3.phenomena import scan_phenomena
from experiments.circular_v2.r3.card_advantage import visible_ca
from experiments.circular_v2.r3.trace_ca import trace_prefix
from experiments.circular_v2.r3.horizon import root_horizon_summary
from experiments.circular_v2.r3.representatives import find_reps, analyze_prefix
from experiments.circular_v2.r3.search_r3 import run_search
from experiments.circular_v2.r3.counterfactual import (
    run_single_blocks, run_action_blocks, run_card_bans, run_shapley,
)
from experiments.circular_v2.r3.nine_blocks import BLOCKS, ACTION_BLOCKS
from experiments.circular_v2.r3.pareto_r3 import run_pareto
from experiments.circular_v2.r3.performance_r3 import (
    run_order_budget_matrix, run_strategies, state_cache_overlap, upper_bounds,
    exhaustive_small,
)


def _accounting_summary(acc):
    out = {}
    for k, v in acc.items():
        t = v.get("target") or {}
        out[k] = {
            "initial_ca": v["initial_ca"]["value"],
            "target_ca": (t.get("ca") or {}).get("value"),
            "target_step": t.get("step"),
            "final_ca": v["final_ca"]["value"],
            "steps": len(v["steps"]),
        }
    return out


def _write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out-dir", default="experiments/circular_v2")
    args = ap.parse_args()
    out_dir = Path(args.out_dir)
    root = find_root()
    t0 = time.perf_counter()
    spec = make_scenario(name="r3_main")

    accounting = run_accounting()
    interference = run_interference()
    math_section = {"effects": effect_table(), "joint_tables": joint_tables()}
    flaws = run_flaws()

    ens = run_ensemble(spec, budget=1200, orders=("default", "rotate"),
                       timeout=120.0, root=root, track_unstable=False)
    initial = trace_prefix(spec, [], root=root)["initial_ca"]
    main = {
        "budget": 1200, "per_order_budget": 600,
        "orders": ["default", "rotate"],
        "per_order": ens["per_order"], "nodes": ens["nodes"],
        "distinct_boards": ens["distinct_boards"],
        "terminal_count": ens["terminal_count"],
        "distinct_terminal_ca_vectors": ens["distinct_terminal_ca_vectors"],
        "terminal_value_max": ens["terminal_value_max"],
        "terminal_by_rank": ens["terminal_by_rank"],
        "stable_by_rank": ens["ca_hook"]["stable_by_rank"],
        "stable_peak": ens["ca_hook"]["stable_peak"],
        "initial_ca": initial,
        "horizons": root_horizon_summary(ens["ca_hook"], initial, budget_hit=True),
        "phenomena": scan_phenomena(ens["terminals"]),
        "phenomena_note": (
            "The main goal-less scenario has no opponent hand/field cards, "
            "so Laplacian send and Diameter-granted negate cannot trigger; "
            "real-engine supplemental cases cover both."
        ),
    }
    unstable = run_search(spec, budget=200, timeout=90.0, order="default",
                          root=root, track_unstable=True, measure_memory=False)
    main["unstable_probe"] = {
        "nodes": unstable["summary"]["stats"]["nodes_explored"],
        "stable_peak": unstable["summary"]["ca_hook"]["stable_peak"],
        "unstable_peak": unstable["summary"]["ca_hook"]["unstable_peak"],
        "unstable_count": unstable["summary"]["ca_hook"]["unstable_count"],
    }

    reps = find_reps(ens["raw_terminals"])
    rep_potentials = {
        "search_superfactorial_stop": [
            {"max_turn": 2, "budget": 400, "order": "rotate"},
            {"max_turn": 3, "budget": 400, "order": "rotate"},
        ],
        "full_endboard": [{"max_turn": 3, "budget": 200, "order": "rotate"}],
        "superfactorial_opponent_turn": [],
    }
    rep_results, stepwise = {}, {}
    for name, prefix in reps.items():
        data = analyze_prefix(spec, prefix, root,
                              potentials=rep_potentials.get(name, []))
        rep_results[name] = data
        stepwise[name] = {
            "prefix": prefix, "trace": data["trace"],
            "rollout": data["rollout"],
        }
    stepwise["accounting"] = accounting

    cf = {"single_blocks": run_single_blocks(
        spec, list(BLOCKS), budgets=(200, 400),
        orders=("default", "rotate"), timeout=90.0, root=root,
        workers=args.workers)}
    cf["action_blocks"] = run_action_blocks(
        spec, list(ACTION_BLOCKS), budget=300, order="rotate", timeout=90.0,
        root=root, workers=args.workers)
    ban_specs = {"baseline": spec}
    for label, card in (("ban_circular", CIRC), ("ban_sigma", SIGMA),
                        ("ban_superfactorial", FACT), ("ban_alembertian", DAL),
                        ("ban_heatsoul", HEAT), ("ban_laplacian", LAP)):
        ban_specs[label] = make_scenario(name=label, remove=card)
    cf["card_bans"] = run_card_bans(ban_specs, budget=300, order="rotate",
                                    timeout=90.0, root=root, workers=args.workers)
    cf["shapley"] = run_shapley(
        spec, ["circular_search", "sigma_grave_ss", "heatsoul_draw",
               "superfactorial_activate"], metric="stable_peak",
        budget=300, order="rotate", timeout=90.0, root=root,
        workers=args.workers)

    pareto = run_pareto(budget=1500, timeout=120.0, root=root)
    perf = {
        "matrix": run_order_budget_matrix(
            spec, budgets=(200, 600, 1200), orders=("default", "rotate"),
            timeout=120.0, root=root, workers=args.workers),
        "strategies": run_strategies(spec, budget=600, timeout=120.0,
                                     root=root, do_parallel=True),
        "state_cache_overlap": state_cache_overlap(spec, budget=300, root=root),
        "small_exhaustive": exhaustive_small(root=root),
        "upper_bounds": upper_bounds(spec),
    }

    results = {
        "experiment": "circular_v2_round3_card_advantage_counterfactual",
        "branch": "experiment/circular-v2-solver",
        "elapsed_sec": round(time.perf_counter() - t0, 3),
        "accounting": _accounting_summary(accounting),
        "interference": interference,
        "math_model": math_section,
        "flaws": flaws,
        "main_experiment": main,
        "representatives": rep_results,
        "pareto_comparison": pareto,
        "performance": perf,
    }
    _write(out_dir / "round3_results.json", results)
    _write(out_dir / "round3_counterfactual.json", cf)
    _write(out_dir / "round3_stepwise.json", stepwise)
    _write(out_dir / "round3_search.json", perf)
    print(json.dumps({
        "elapsed_sec": results["elapsed_sec"],
        "boards": main["distinct_boards"],
        "stable_peak": main["stable_peak"],
        "representatives": sorted(reps),
        "pareto_frontier": pareto["baseline"]["frontier_size"],
        "shapley": cf["shapley"]["shapley"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
