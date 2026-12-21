"""Reproducible runner for the Circular V2 automatic-search experiment."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from script_model.engine.corpus import Corpus
from experiments.circular_v2.card_data import FILLERS
from experiments.circular_v2.diff_test import differential
from experiments.circular_v2.experiment_cases import (
    diff_summary, run_dependency_checks, run_removals, run_routes)
from experiments.circular_v2.native_duel import find_root
from experiments.circular_v2.report import render_report
from experiments.circular_v2.scenarios import make_scenario
from experiments.circular_v2.semantic_support import build_support
from experiments.circular_v2.solver import solve


def _input_hashes(corpus):
    return {
        "dll_sha256": corpus.hashes[str(corpus.dll)],
        "cards_cdb_sha256": corpus.hashes[str(corpus.cdb)],
        "script_zip_sha256": corpus.hashes[str(corpus.zip_path)],
    }


def _metadata():
    return {
        "seed": 7, "turn_limit": 2, "initial_hand": 5,
        "main_deck_total": 40, "extra_deck": 5, "filler_ids": FILLERS,
        "first_player": 0, "duel_rule": 5, "duel_options": "start_duel(5<<16)",
        "unweighted": True,
        "opponent_policies": "passive/send/negate deterministic (opponent.py)",
        "reproduce": "python experiments/circular_v2/run_experiment.py",
        "tests": "python -m unittest discover -s experiments/circular_v2/tests -t .",
    }


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path)
    p.add_argument("--nodes", type=int, default=3000)
    p.add_argument("--timeout", type=float, default=30.0)
    p.add_argument("--depth", type=int, default=180)
    p.add_argument("--removal-nodes", type=int, default=1400)
    p.add_argument("--removal-timeout", type=float, default=35.0)
    p.add_argument("--out", type=Path,
                   default=Path("experiments/circular_v2/results.json"))
    p.add_argument("--report", type=Path,
                   default=Path("experiments/circular_v2/REPORT.md"))
    p.add_argument("--diff", "--diff-only", dest="diff_only",
                   action="store_true",
                   help="only run primary fixed-response Lua vs V2 differential")
    args = p.parse_args(argv)
    root = args.root.resolve() if args.root else find_root()
    if args.diff_only:
        spec = make_scenario()
        res = solve(spec, "primary", max_nodes=args.nodes,
                    max_depth=args.depth, timeout=args.timeout, root=root)
        if res["solution"] is None:
            print(json.dumps({"error": "primary solution not found",
                              "status": res["status"], "stats": res["stats"]},
                             ensure_ascii=False))
            return 1
        out = diff_summary(differential(spec, res["solution"]["prefix"], root=root))
        out["command"] = "python experiments/circular_v2/run_experiment.py --diff"
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0 if out["equal"] else 2
    routes = run_routes(args.nodes, args.timeout, args.depth)
    removals = run_removals(args.removal_nodes, args.removal_timeout, args.depth)
    dependencies = run_dependency_checks()
    corpus = Corpus(root=root)
    try:
        support = build_support(corpus, routes)
        hashes = _input_hashes(corpus)
    finally:
        corpus.close()
    primary_spec = make_scenario()
    primary_res = solve(primary_spec, "primary", max_nodes=args.nodes,
                        max_depth=args.depth, timeout=args.timeout, root=root)
    primary_diff = differential(primary_spec, primary_res["solution"]["prefix"],
                                root=root)
    results = {
        "experiment": "circular_v2_engine_search",
        "metadata": _metadata(),
        "input_hashes": hashes,
        "search": {
            "max_nodes": args.nodes, "timeout_sec": args.timeout,
            "max_depth": args.depth, "removal_max_nodes": args.removal_nodes,
            "removal_timeout_sec": args.removal_timeout,
            "status_values": ["found", "exhausted_no_solution",
                              "budget_exhausted", "blocked"],
            "state_signature": [
                "turn/phase/LP", "all ordered zones incl. disabled/overlays/position",
                "deck order and activity counters",
                "prompt raw payload hash", "chain_active stack",
                "current-turn and total activation/summon/set counts",
            ],
        },
        "differential_sources": {
            "lua": primary_diff["lua"]["sources"],
            "v2": primary_diff["v2"]["sources"],
            "lua_fallbacks": primary_diff["lua"]["fallbacks"],
            "v2_fallbacks": primary_diff["v2"]["fallbacks"],
            "reproducer": primary_diff["reproducer"],
        },
        "routes": routes,
        "removals": removals,
        "removal_dependencies": dependencies,
        "semantic_support": support,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(results, ensure_ascii=False,
                                   separators=(",", ":")), encoding="utf-8")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(render_report(results), encoding="utf-8")
    print(json.dumps({"routes": {r["name"]: r["status"] for r in routes},
                      "removals": {r["card"]: r["status"] for r in removals},
                      "json": str(args.out), "report": str(args.report)},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
