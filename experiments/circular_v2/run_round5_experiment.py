"""Run resumable Round-5 experiments: python -m experiments.circular_v2.run_round5_experiment --sections audit,openings,..."""
import argparse
import os
import platform
import sys
import time
from pathlib import Path

from .native_duel import find_root
from .r5 import (run_core_sections as core, run_dynamic_sections as dyn,
                 run_perf_section as perfsec, run_route_section as routes,
                 run_v2_section as v2sec)
from .r5.exp_basics import card_names
from .r5.io_utils import load_json, save_json

ORDER = ("audit", "openings", "singles", "pairs", "added", "compare", "best",
         "deep", "perf", "interference", "conditional", "hidden", "orders",
         "routes", "v2")


def _rss():
    try:
        import psutil
        return psutil.Process().memory_info().rss // 1024
    except Exception:
        return None


def _total_mem():
    try:
        import psutil
        return psutil.virtual_memory().total // 1024
    except Exception:
        return None


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--sections", default="all")
    ap.add_argument("--n-openings", type=int, default=6)
    ap.add_argument("--n-compare", type=int, default=12)
    args = ap.parse_args(argv)
    root = find_root()
    results_dir = root / "experiments" / "circular_v2" / "r5_results"
    cache_dir = root / "_out" / "r5_cache"
    results_dir.mkdir(parents=True, exist_ok=True)
    cache_dir.mkdir(parents=True, exist_ok=True)
    sections = (list(ORDER) if args.sections == "all"
                else [s.strip() for s in args.sections.split(",") if s.strip()])
    unknown = [s for s in sections if s not in ORDER]
    if unknown:
        raise SystemExit(f"unknown sections: {unknown}")
    corpus = None
    meta = load_json(results_dir / "meta.json", default={}) or {}
    meta.setdefault("sections", [])
    meta.setdefault("root", str(root))
    meta.setdefault("environment", {
        "python": sys.version.split()[0], "platform": platform.platform(),
        "cpu_count": os.cpu_count(),
        "memory_total_kb": _total_mem(),
    })
    meta["started"] = time.time()
    try:
        for sec in ORDER:
            if sec not in sections:
                continue
            from script_model.engine.corpus import Corpus
            if corpus is None:
                corpus = Corpus(root=root)
            names = card_names(root)
            t0 = time.perf_counter()
            rss0 = _rss()
            print(f"[r5] start {sec}", flush=True)
            if sec == "audit":
                core.section_audit(root, results_dir)
            elif sec == "openings":
                core.section_openings(root, results_dir)
            elif sec == "singles":
                core.section_singles(root, corpus, names, cache_dir, results_dir)
            elif sec == "pairs":
                core.section_pairs(root, corpus, names, cache_dir, results_dir)
            elif sec == "added":
                core.section_added_45(root, corpus, names, results_dir)
            elif sec == "compare":
                core.section_compare(root, corpus, names, results_dir,
                                     n_openings=args.n_compare)
            elif sec == "best":
                core.section_best(root, results_dir)
            elif sec == "deep":
                dyn.section_deep(root, corpus, names, results_dir)
            elif sec == "perf":
                perfsec.section_perf(root, corpus, names, results_dir, cache_dir)
            elif sec == "interference":
                dyn.section_interference(root, corpus, names, results_dir,
                                         cache_dir, n_openings=args.n_openings)
            elif sec == "conditional":
                dyn.section_conditional(root, corpus, names, results_dir,
                                        cache_dir)
            elif sec == "hidden":
                dyn.section_hidden(root, corpus, names, results_dir)
            elif sec == "orders":
                dyn.section_orders(root, corpus, names, results_dir)
            elif sec == "routes":
                routes.section_routes(root, corpus, names, results_dir)
            elif sec == "v2":
                v2sec.section_v2(root, corpus, names, results_dir)
            dt = round(time.perf_counter() - t0, 2)
            entry = {"section": sec, "elapsed_sec": dt, "rss_kb_before": rss0,
                     "rss_kb_after": _rss(), "when": time.time()}
            meta["sections"] = [x for x in meta["sections"]
                                if x.get("section") != sec] + [entry]
            save_json(results_dir / "meta.json", meta)
            print(f"[r5] done {sec} {dt}s rss {_rss()}", flush=True)
    finally:
        if corpus is not None:
            corpus.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
