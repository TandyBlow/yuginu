"""R17 search CLI: A/B/C/D integration, time budgets, real 40-card search."""
import argparse
import json
import time
from pathlib import Path

from .backend import shared_corpus_instance
from .bench_util import build_scenarios
from .bench_search import search_matrix, time_budget_runs
from .real_search import run_real_search
from .verify_backend import write_json

ROOT = Path(__file__).resolve().parents[3]
OUT_DIR = ROOT / "experiments/circular_v2/r17_results"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(OUT_DIR / "search_integration.json"))
    ap.add_argument("--reps", type=int, default=2)
    ap.add_argument("--real-budget", type=int, default=400)
    ap.add_argument("--real-seeds", default="1,7")
    ap.add_argument("--groups", default="")
    ap.add_argument("--skip-integration", action="store_true")
    ap.add_argument("--skip-timebudget", action="store_true")
    ap.add_argument("--skip-real", action="store_true")
    ap.add_argument("--real-dir", default=str(OUT_DIR / "real_search"))
    args = ap.parse_args(argv)
    t0 = time.perf_counter()
    corpus = shared_corpus_instance()
    sc = build_scenarios(corpus)
    out = {"schema": "r17_search_v1"}
    if not args.skip_integration:
        out["integration"] = {}
        for name, budget in (("three_be", 200), ("two_be", 60),
                             ("three_be_negate", 60),
                             ("real_40_zhanji", 60)):
            kw = {}
            if name == "three_be_negate":
                kw = {"opponent_mode": "universal", "interference_budget": 1}
            out["integration"][name] = search_matrix(
                corpus, sc, name, budget, args.reps, **kw)
        out["route_consistency"] = {
            k: {"route_consistent": v["route_consistent"],
                "configs_status": {c: r["status"] for c, r in v["configs"].items()},
                "configs_expansions": {c: r["expansions"] for c, r in v["configs"].items()}}
            for k, v in out["integration"].items()}
    if not args.skip_timebudget:
        out["time_budget"] = time_budget_runs(corpus, sc)
    if not args.skip_real:
        seeds = [int(x) for x in args.real_seeds.split(",") if x.strip()]
        groups = [g for g in args.groups.split(",") if g] or None
        real = run_real_search(corpus=corpus, budget=args.real_budget,
                               seeds=seeds, out_dir=args.real_dir,
                               groups=groups)
        out["real_search_summary"] = real["summary"]
        out["real_search_path"] = str(Path(args.real_dir) / "summary.json")
    out["elapsed_sec"] = round(time.perf_counter() - t0, 3)
    write_json(Path(args.out), out)
    print(json.dumps({
        "out": args.out, "elapsed_sec": out["elapsed_sec"],
        "route_consistency": out.get("route_consistency"),
        "time_budget": out.get("time_budget"),
        "real_search_summary": out.get("real_search_summary")}, ensure_ascii=False, indent=1, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
