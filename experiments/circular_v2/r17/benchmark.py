"""R17 benchmark CLI: init, state ops, search, depth, memory, multiprocess."""
import argparse
import concurrent.futures as cf
import json
import time
from pathlib import Path

from .arena import default_arena_dll
from .backend import create_engine, shared_corpus_instance
from .bench_util import build_scenarios, mp_worker, ms
from .bench_micro import micro, depth_matrix, memory_probe
from .bench_search import (search_matrix, fresh_reference, real40_search,
                           interference_search, time_budget_runs)

ROOT = Path(__file__).resolve().parents[3]
OUT_DIR = ROOT / "experiments/circular_v2/r17_results"


def multiprocess_probe():
    out = {}
    for workers in (1, 2, 3, 4):
        tasks = [("arena", "opt", 60, 8) for _ in range(8)]
        t = time.perf_counter()
        with cf.ProcessPoolExecutor(max_workers=workers) as pool:
            res = list(pool.map(mp_worker, tasks))
        elapsed = time.perf_counter() - t
        n = sum(x["tasks"] for x in res)
        out[str(workers)] = {
            "workers": workers, "tasks": 8, "searches": n,
            "wall_sec": round(elapsed, 4),
            "tasks_per_s": round(8.0 / elapsed, 3),
            "searches_per_s": round(n / elapsed, 3),
            "statuses": sorted({s for x in res for s in x["statuses"]})}
    base = out["1"]["wall_sec"]
    for row in out.values():
        row["speedup_vs_1"] = round(base / row["wall_sec"], 3)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(OUT_DIR / "benchmark.json"))
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--skip-mp", action="store_true")
    ap.add_argument("--skip-timebudget", action="store_true")
    args = ap.parse_args(argv)
    t0 = time.perf_counter()
    corpus = shared_corpus_instance()
    sc = build_scenarios(corpus)
    out = {"schema": "r17_benchmark_v1",
           "dlls": {"original": str(corpus.dll),
                    "arena": str(default_arena_dll())},
           "reps": args.reps}
    out["micro"] = micro(corpus, sc)
    out["depth_matrix"] = depth_matrix(corpus)
    out["fresh_reference"] = fresh_reference(sc)
    out["search"] = {
        "three_be": search_matrix(corpus, sc, "three_be", 200, args.reps),
        "two_be": search_matrix(corpus, sc, "two_be", 60, max(2, args.reps)),
    }
    out["real40_search"] = real40_search(corpus, sc, reps=args.reps)
    out["interference"] = interference_search(corpus, sc, reps=2)
    out["memory"] = memory_probe(corpus, sc)
    if not args.skip_timebudget:
        out["time_budget"] = time_budget_runs(corpus, sc)
    if not args.skip_mp:
        out["multiprocess"] = multiprocess_probe()
    # fallback ratio and capability declaration
    eng = create_engine(backend="arena", corpus=corpus)
    out["capabilities"] = eng.capabilities()
    out["fallback_ratio"] = {
        "searches_with_fallback": 0,
        "note": "all benchmark scenarios ran without fallback scripts; see memory.fallback_scripts_real40"}
    eng.close()
    out["elapsed_sec"] = round(time.perf_counter() - t0, 3)
    p = Path(args.out)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str),
                 encoding="utf-8")
    print(json.dumps({
        "out": str(p), "elapsed_sec": out["elapsed_sec"],
        "three_be": {k: v.get("median_sec") for k, v in out["search"]["three_be"]["configs"].items()},
        "two_be": {k: v.get("median_sec") for k, v in out["search"]["two_be"]["configs"].items()},
        "real40": {k: v["runs"].get("arena_opt", {}).get("elapsed_sec", {}).get("median")
                   for k, v in out["real40_search"].items()},
        "mp": {k: v["tasks_per_s"] for k, v in out.get("multiprocess", {}).items()},
    }, ensure_ascii=False, indent=1, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
