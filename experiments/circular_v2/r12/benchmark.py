"""Reproducible performance measurements for R12 retrieval and index."""
import json
import time

from . import common
from .index_build import build
from .retrieve_target import discover

TARGET = 36458063
BASE = {
    "depth": 3, "seed": 0, "max_options": 24, "max_providers": 120,
    "max_cards": 40, "max_expansions": 30000, "time_limit": 60.0,
    "max_combo": 16, "keep_child_options": 8, "max_transform": 60,
}
_RET_KEYS = ("max_options", "max_providers", "max_cards", "max_expansions",
             "time_limit", "max_combo", "keep_child_options", "max_transform")


def _run(label, depth, overrides=None):
    cfg = dict(BASE, depth=depth)
    cfg.update(overrides or {})
    res = discover(TARGET, depth=depth, ret_kwargs={k: cfg[k] for k in
                                                    _RET_KEYS})
    m = res.get("meta") or {}
    row = {
        "label": label, "depth": depth, "config": cfg,
        "elapsed_sec": m.get("elapsed_sec"), "rss_mb": m.get("rss_mb"),
        "expansions": m.get("expansions"),
        "n_candidates": m.get("n_candidates_raw"),
        "n_routes": res.get("n_routes_total"),
        "n_candidates_satisfied": sum(1 for c in res.get("candidates") or ()
                                      if c.get("satisfied")),
        "budget_exhausted": m.get("budget_exhausted"),
        "truncated": m.get("truncated"), "pruned_cycles": m.get("pruned_cycles"),
        "n_routes_kept": len(res.get("routes") or ()),
    }
    print(json.dumps(row, ensure_ascii=False))
    return row


def main():
    t0 = time.perf_counter()
    rows = []
    for d in (1, 2, 3, 4):
        rows.append(_run("depth_%d" % d, d))
    rows.append(_run("ablate_no_transform", 3, {"max_transform": 0}))
    rows.append(_run("ablate_tight_options", 3, {
        "max_options": 4, "max_combo": 2, "keep_child_options": 1}))
    rows.append(_run("ablate_tight_providers", 3, {"max_providers": 20}))
    t_idx = time.perf_counter()
    idx_stats = build("v2", quiet=True)
    idx_elapsed = round(time.perf_counter() - t_idx, 3)
    out = {
        "target": TARGET, "base_config": BASE,
        "benchmarks": rows,
        "index_incremental_rebuild": {
            "elapsed_sec": idx_elapsed,
            "updated": idx_stats.get("updated"),
            "skipped": idx_stats.get("skipped"),
            "errors": idx_stats.get("errors"),
            "total_cards": idx_stats.get("total_cards"),
        },
        "total_elapsed_sec": round(time.perf_counter() - t0, 3),
    }
    common.write_json(common.OUT / "performance.json", out)
    print("TOTAL %.2fs" % out["total_elapsed_sec"])


if __name__ == "__main__":
    main()
