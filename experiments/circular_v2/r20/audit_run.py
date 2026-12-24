"""Run the per-sample paired audit with caching and resume."""
import argparse
import json
import multiprocessing as mp
import time
from collections import Counter
from pathlib import Path

from ..r19 import paths as P19
from . import audit_common as C
from . import audit_core
from . import paths
from . import taxonomy as T

CORE = [("yaosheng", "base"), ("yaosheng", "free"),
        ("zhanji", "base"), ("zhanji", "free")]
ALL = CORE + [("yaosheng", "cap2"), ("yaosheng", "singleton"),
              ("zhanji", "cap2"), ("zhanji", "singleton")]
ACCEPT_KEYS = ("opening_hand", "category", "status", "found", "replay_ok",
               "route_len", "expansions", "search_sec", "budget",
               "time_limit")


def _task(rec, cache_dir):
    t = {"profile": rec["profile"], "variant": rec["variant"],
         "seed": int(rec["seed"]), "self_deck": rec["self_deck"],
         "opp_deck": rec["opp_deck"],
         "accept": {k: rec.get(k) for k in ACCEPT_KEYS}}
    t["cache_path"] = str(Path(cache_dir) /
                          f"{t['profile']}_{t['variant']}_{t['seed']}.json")
    return t


def _variant_summary(rs, acc_by_key):
    s = T.summarize(rs)
    s["decompose"] = T.decompose(rs)
    s["corrected_matched"] = sum(1 for r in rs if r.get("matched"))
    s["r19_matched"] = sum(1 for r in rs if r.get("matched_r19"))
    s["b_win"] = sum(1 for r in rs if (r.get("search") or {}).get("win"))
    s["b_recheck_win"] = sum(
        1 for r in rs
        if ((r.get("search") or {}).get("recheck") or {}).get("win"))
    rc = [r for r in rs if (r.get("search") or {}).get("recheck")]
    s["b_recheck_n"] = len(rc)
    s["b_recheck_failed"] = sum(
        1 for r in rc if not r["search"]["recheck"].get("win"))
    s["r19_category_agreement"] = sum(
        1 for r in rs
        if acc_by_key.get((r["profile"], r["variant"], r["seed"]), {}).get(
            "category") == (r.get("search") or {}).get("category"))
    return s


def run_audit(scope="core", workers=14, force=False, pairs=None):
    t0 = time.perf_counter()
    acc = P19.read_json(P19.OUT / "acceptance.json")["records"]
    pairs = pairs or (CORE if scope == "core" else ALL)
    acc_by_key = {(r["profile"], r["variant"], r["seed"]): r for r in acc}
    cache_dir = paths.ensure(paths.CACHE / "audit")
    tasks = []
    for r in acc:
        if (r["profile"], r["variant"]) in pairs:
            tasks.append(_task(r, cache_dir))
    records, pending = [], []
    hits = 0
    for t in tasks:
        cp = Path(t["cache_path"])
        if cp.exists() and not force:
            records.append(paths.read_json(cp))
            hits += 1
        else:
            pending.append(t)
    new_recs = []
    if pending:
        if workers <= 1:
            C.init_worker()
            new_recs = [audit_core.audit_sample(t) for t in pending]
        else:
            ctx = mp.get_context("spawn")
            with ctx.Pool(processes=workers, initializer=C.init_worker) as pool:
                new_recs = list(pool.imap_unordered(
                    audit_core.audit_sample, pending, chunksize=1))
    records.extend(new_recs)
    records.sort(key=lambda r: (r["profile"], r["variant"], r["seed"]))
    by_variant = {}
    for prof, var in pairs:
        rs = [r for r in records if r["profile"] == prof and
              r["variant"] == var]
        if rs:
            by_variant[f"{prof}:{var}"] = _variant_summary(rs, acc_by_key)
    out = {
        "scope": scope, "pairs": [f"{p}:{v}" for p, v in pairs],
        "n": len(records), "cache_hits": hits, "cache_misses": len(pending),
        "classes_definition": T.CLASSES,
        "summary": T.summarize(records),
        "decompose": T.decompose(records),
        "by_variant": by_variant,
        "records": records,
        "elapsed_sec": round(time.perf_counter() - t0, 2),
        "note": ("B is the stored R19 acceptance run (H1 400 nodes/5s); "
                 "wins are re-run for H verification and route recovery. "
                 "C/D replay the full source route from duel start; "
                 "F is plan T1/T2 plus H1 repair; E is local H1 replan from "
                 "the deepest failed prefix. All wins verified on original "
                 "ocgcore via verify_route or independent replay."),
    }
    name = "audit_predictions.json" if scope != "extra" else \
        "audit_predictions_extra.json"
    paths.write_json(paths.OUT / name, out)
    return {k: v for k, v in out.items() if k != "records"}


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--scope", choices=("core", "all"), default="core")
    p.add_argument("--workers", type=int, default=14)
    p.add_argument("--force", action="store_true")
    a = p.parse_args(argv)
    res = run_audit(scope=a.scope, workers=a.workers, force=a.force)
    print(json.dumps(res, ensure_ascii=False, indent=1, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
