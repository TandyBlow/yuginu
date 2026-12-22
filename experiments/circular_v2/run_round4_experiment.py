"""Round-4 search infrastructure experiment runner."""
import argparse
import csv
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from experiments.circular_v2.native_duel import find_root
from experiments.circular_v2.scenarios import make_scenario
from experiments.circular_v2.r4.bench_parallel import parallel_probe
from experiments.circular_v2.r4.census import prompt_class
from experiments.circular_v2.r4.exp_basic import (
    census_section, equivalence_section, openings_section,
    script_config_section, v2_static_section, ydk_section)
from experiments.circular_v2.r4.exp_reuse import interference_section, reuse_section
from experiments.circular_v2.r4.exp_search import run_search_experiments
from experiments.circular_v2.r4.engine_state_probe import persistent_core_probe
from experiments.circular_v2.r4.routes import build_known_routes
from experiments.circular_v2.native_protocol import MSG


def _log(msg):
    print(f"[r4] {msg}", flush=True)


def _write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _flatten_rows(search_results):
    rows = []
    for section, items in search_results.items():
        if section.endswith("_union") or section.endswith("_by_algorithm"):
            continue
        if isinstance(items, dict):
            continue
        for r in items:
            j = r.get("job", {})
            re = r.get("route_eval") or {}
            rows.append({
                "section": section,
                "script_source": j.get("script_source"),
                "algorithm": j.get("algorithm"),
                "pruning_mode": j.get("pruning_mode"),
                "action_order": j.get("action_order"),
                "opponent_policy": j.get("opp_policy"),
                "node_budget": j.get("node_budget"),
                "time_budget": j.get("time_budget"),
                "seed": j.get("seed"),
                "elapsed_sec": r.get("elapsed_sec"),
                "nodes": r.get("stats", {}).get("nodes_explored"),
                "decisions": r.get("stats", {}).get("decisions"),
                "responses": r.get("stats", {}).get("responses_seen"),
                "boards": r.get("coverage", {}).get("distinct_visible_boards"),
                "tactics": r.get("coverage", {}).get("distinct_tactic_representatives"),
                "raw_terminals": r.get("coverage", {}).get("raw_terminals"),
                "route_targets_hit": re.get("targets_hit"),
                "route_targets_total": re.get("targets_total"),
                "route_indep_hit": re.get("independent_hit"),
                "route_indep_total": re.get("independent_total"),
                "decisions_per_sec": r.get("throughput", {}).get("decisions_per_sec"),
                "prefix_replay_share": r.get("throughput", {}).get("prefix_replay_share"),
                "duplicate_state_ratio": r.get("throughput", {}).get("duplicate_state_ratio"),
            })
    return rows


def _decision_classes(row):
    counts = row.get("stats", {}).get("decision_prompt_types") or {}
    by_name = {v: k for k, v in MSG.items()}
    out = {}
    for name, n in counts.items():
        cls = prompt_class({"type": by_name.get(name)})
        out[cls] = out.get(cls, 0) + n
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out-dir", default="experiments/circular_v2")
    ap.add_argument("--include-long", action="store_true")
    ap.add_argument("--include-300s", action="store_true")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--budget-1500-sec", type=float, default=None)
    args = ap.parse_args(argv)
    out_dir = Path(args.out_dir)
    root = find_root()
    t0 = time.perf_counter()
    spec = make_scenario()
    known_path = out_dir / "r4_known_routes.json"
    partial_path = out_dir / "round4_results.partial.json"
    results = {}
    if args.resume and partial_path.exists():
        results = json.loads(partial_path.read_text(encoding="utf-8"))
        _log("resume: " + ",".join(sorted(results)))
    known = results.get("known_routes") or build_known_routes(root, cache_path=known_path)
    results.update({"experiment": "circular_v2_round4_search_infrastructure",
                    "branch": "experiment/circular-v2-solver",
                    "root": str(root), "known_routes": known})

    def checkpoint():
        results["elapsed_sec"] = round(time.perf_counter() - t0, 3)
        _write_json(partial_path, results)

    def section(key, fn):
        if key in results:
            return
        _log(key)
        results[key] = fn()
        checkpoint()

    section("script_config", lambda: script_config_section(spec, root))
    section("engine_state", lambda: persistent_core_probe(root=root, reps=2))
    section("decision_census", lambda: census_section(spec, root, known))
    section("state_equivalence", lambda: equivalence_section(root))
    section("v2_static", lambda: v2_static_section(root))
    section("ydk", lambda: ydk_section(root))
    section("openings", lambda: openings_section(spec))
    section("reuse", lambda: reuse_section(root, spec))
    section("interference", lambda: interference_section(root, known))
    section("parallel", lambda: parallel_probe(spec, workers=args.workers, jobs=4,
                                               nodes=60, timeout=30.0))
    if not results.get("search_complete"):
        _log("search matrices")
        base = results.get("search", {})

        def search_progress(search_out):
            results["search"] = search_out
            checkpoint()

        search = run_search_experiments(
            root, known, workers=args.workers, include_long=args.include_long,
            include_300s=args.include_300s, existing=base,
            progress=search_progress)
        results["search"] = search
        results["search_complete"] = True
        checkpoint()
    search = results["search"]
    budget_rows = search.get("budget_sweep", [])
    if budget_rows:
        row800 = next((r for r in budget_rows
                       if r["job"]["algorithm"] == "dfs"
                       and r["job"]["node_budget"] == 800
                       and r["job"]["action_order"] == "default"), None)
        results["decision_census"]["search_800_classes"] = (
            _decision_classes(row800) if row800 else {})
    # Scale estimate uses measured 1500-node DFS default run when present.
    row1500 = next((r for r in budget_rows
                    if r["job"]["algorithm"] == "dfs"
                    and r["job"]["node_budget"] == 1500
                    and r["job"]["action_order"] == "default"), None)
    sec = (row1500["elapsed_sec"] if row1500
           else (args.budget_1500_sec or 22.0))
    n_physical = results["openings"]["nine_deck"]["physical_hands"]
    n_multiset = results["openings"]["nine_deck"]["distinct_multisets"]
    results["scale_estimate"] = {
        "measured_1500_node_search_sec": sec,
        "nine_deck_physical_hands": n_physical,
        "nine_deck_distinct_multisets": n_multiset,
        "single_core_physical_days": round(n_physical * sec / 86400, 2),
        "single_core_multiset_days": round(n_multiset * sec / 86400, 2),
        "assumption": "1500-node DFS time applied to every opening; no prefix/template reuse or parallelism",
        "kind": "mathematical_estimate",
    }
    results["elapsed_sec"] = round(time.perf_counter() - t0, 3)
    _write_json(out_dir / "round4_results.json", results)
    rows = _flatten_rows(search)
    _write_json(out_dir / "round4_benchmarks.json",
                {"generated_by": "run_round4_experiment.py", "rows": rows})
    if rows:
        with (out_dir / "round4_benchmarks.csv").open("w", newline="",
                                                       encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
    _log(f"done in {results['elapsed_sec']}s")
    print(json.dumps({
        "elapsed_sec": results["elapsed_sec"],
        "known_independent_routes": known["independent_signatures"],
        "budget_rows": len(budget_rows),
        "results": str(out_dir / "round4_results.json"),
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
