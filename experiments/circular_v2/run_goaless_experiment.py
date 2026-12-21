"""Reproducible runner for the round-2 goal-less search experiment."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from script_model.engine.corpus import Corpus
from experiments.circular_v2.card_data import FILLERS
from experiments.circular_v2.scenarios import make_scenario
from experiments.circular_v2.native_duel import find_root
from experiments.circular_v2.goaless_experiment import (
    run_budget_series, run_removal_matrix, run_interference_matrix,
    verify_modes, search_summary, run_order_diversity)
from experiments.circular_v2.goaless_acceptance import (
    run_goal_acceptance, build_representatives)
from experiments.circular_v2.goaless_probes import (
    v2_static_probe, memory_probe, parallel_probe)
from experiments.circular_v2.goaless_report import render_round2_report


def _metadata():
    return {
        "seed": 7, "turn_limit": 2, "initial_hand": 5, "main_deck_total": 40,
        "extra_deck": 5, "filler_ids": FILLERS, "first_player": 0,
        "duel_rule": 5, "duel_options": "start_duel(5<<16)",
        "goal": None, "human_weights": False,
        "opponent_policies": "passive/send/negate deterministic (opponent.py)",
        "reproduce": "python experiments/circular_v2/run_goaless_experiment.py",
        "tests": "python -m unittest discover -s experiments/circular_v2/tests -t .",
    }


def _input_hashes(corpus):
    return {
        "dll_sha256": corpus.hashes[str(corpus.dll)],
        "cards_cdb_sha256": corpus.hashes[str(corpus.cdb)],
        "script_zip_sha256": corpus.hashes[str(corpus.zip_path)],
    }


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path)
    p.add_argument("--budgets", default="100,300,800,1500")
    p.add_argument("--timeout", type=float, default=150.0)
    p.add_argument("--removal-nodes", type=int, default=300)
    p.add_argument("--interference-nodes", type=int, default=250)
    p.add_argument("--acceptance-nodes", type=int, default=400)
    p.add_argument("--representatives", type=int, default=4)
    p.add_argument("--potential-nodes", type=int, default=100)
    p.add_argument("--parallel-nodes", type=int, default=600)
    p.add_argument("--order-nodes", type=int, default=800)
    p.add_argument("--out", type=Path,
                   default=Path("experiments/circular_v2/round2_results.json"))
    p.add_argument("--report", type=Path,
                   default=Path("experiments/circular_v2/ROUND2_REPORT.md"))
    args = p.parse_args(argv)
    root = args.root.resolve() if args.root else find_root()
    budgets = [int(x) for x in args.budgets.split(",") if x.strip()]
    corpus = Corpus(root=root)
    try:
        hashes = _input_hashes(corpus)
        spec = make_scenario()
        mode_checks = verify_modes(root=root)
        budget_rows, (main_res, main_nodes) = run_budget_series(
            spec, budgets, timeout=args.timeout, root=root)
        main_summary = search_summary(main_res)
        main_summary["budget_nodes"] = main_nodes
        order_diversity = run_order_diversity(
            spec, root=root, nodes=args.order_nodes)
        removals = run_removal_matrix(root=root, budget=args.removal_nodes)
        interference = run_interference_matrix(
            root=root, budget=args.interference_nodes)
        reps = build_representatives(
            main_res, spec, root, corpus, limit=args.representatives,
            potential_nodes=args.potential_nodes)
        acceptance = run_goal_acceptance(
            root, corpus, main_res, spec, budget=args.acceptance_nodes,
            timeout=90.0)
        probes = {
            "memory": memory_probe(spec, nodes=60, root=root),
            "parallel": parallel_probe(spec, total_nodes=args.parallel_nodes,
                                       timeout=args.timeout, root=root),
            "v2_static": v2_static_probe(root),
        }
    finally:
        corpus.close()
    results = {
        "experiment": "circular_v2_goaless_resource_model",
        "metadata": _metadata(),
        "input_hashes": hashes,
        "main_budget_nodes": main_nodes,
        "mode_verification": mode_checks,
        "budget_series": budget_rows,
        "order_diversity": order_diversity,
        "main_summary": main_summary,
        "removals": removals,
        "interference": interference,
        "representatives": reps,
        "acceptance": acceptance,
        "performance_probes": probes,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(results, ensure_ascii=False), encoding="utf-8")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(render_round2_report(results), encoding="utf-8")
    print(json.dumps({"main_boards": main_summary["board_count"],
                      "frontier": main_summary["pareto_frontier_size"],
                      "reps": len(reps),
                      "removals": len(removals["removals"]),
                      "json": str(args.out), "report": str(args.report)},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
