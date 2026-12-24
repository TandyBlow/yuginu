"""Frozen independent R20 acceptance: run and summarize."""
import json
import multiprocessing as mp
import time
from collections import Counter
from pathlib import Path

from . import paths
from .validate_r20_common import (SEED_START_SENS, _eval_task, _pair_test,
                                  _sha_file, _spearman, _static, _variants,
                                  freeze_manifest)


def run_validation_r20(samples_core=100, samples_ext=50, workers=18,
                        budget=400, time_limit=5.0, sensitivity=True):
    t0 = time.perf_counter()
    man = freeze_manifest(samples_core, samples_ext, budget, time_limit)
    cache_dir = paths.ensure(paths.CACHE / "acceptance_r20")
    tasks = []
    for v, row in zip(_variants(), man["variants"]):
        for s in range(row["seed_start"], row["seed_end"] + 1):
            tasks.append({
                "key": v["key"], "profile": v["profile"],
                "family": v["family"], "seed": s, "deck": v["deck"],
                "opp": v["opp"], "budget": budget, "time_limit": time_limit,
                "cache_path": str(cache_dir / f"{v['key']}_{s}.json")})
    recs, pending = [], []
    for t in tasks:
        cp = Path(t["cache_path"])
        if cp.exists():
            recs.append(paths.read_json(cp))
        else:
            pending.append(t)
    if pending:
        if workers <= 1:
            recs += [_eval_task(t) for t in pending]
        else:
            ctx = mp.get_context("spawn")
            with ctx.Pool(processes=workers) as pool:
                recs += list(pool.imap_unordered(_eval_task, pending,
                                                 chunksize=1))
    recs.sort(key=lambda r: (r["key"], r["seed"]))
    by_key = {}
    for v in _variants():
        rs = [r for r in recs if r["key"] == v["key"]]
        n = len(rs)
        wins = sum(1 for r in rs if r["category"] == "win_confirmed")
        cats = Counter(r["category"] for r in rs)
        stat = _static(v["profile"], v["family"], v["deck"])
        by_key[v["key"]] = {
            "profile": v["profile"], "family": v["family"],
            "deck": paths.rel(v["deck"]),
            "deck_sha256": _sha_file(v["deck"]),
            "n": n, "wins": wins,
            "win_rate": round(wins / n, 6) if n else None,
            "ci95": paths.wilson(wins, n) if n else None,
            "categories": dict(cats),
            "static_percent": stat,
            "calibration_gap_pp": round(
                (100.0 * wins / n if n else 0) - stat, 4),
            "mean_search_sec": round(
                sum((r.get("search_sec") or 0) for r in rs) / n, 3)
            if n else 0,
        }
    paired = {}
    maps = {}
    for key, doc in by_key.items():
        maps[key] = {r["seed"]: r["category"] == "win_confirmed"
                     for r in recs if r["key"] == key}
    for prof in ("yaosheng", "zhanji"):
        for fam in ("free", "cap2", "singleton"):
            for a, b in ((f"r20_{fam}", f"r19_{fam}"),
                         (f"r20_{fam}", "human"),
                         (f"r19_{fam}", "human")):
                ka, kb = f"{a}_{prof}", f"{b}_{prof}" if b != "human" else \
                    f"human_{prof}"
                if ka in maps and kb in maps:
                    paired[f"{a}_vs_{b}_{prof}"] = _pair_test(
                        maps[ka], maps[kb])
    ranking = {}
    for prof in ("yaosheng", "zhanji"):
        for fam in ("free", "cap2", "singleton"):
            keys = [f"human_{prof}", f"r19_{fam}_{prof}", f"r20_{fam}_{prof}"]
            keys = [k for k in keys if k in by_key]
            xs = [by_key[k]["static_percent"] for k in keys]
            ys = [100.0 * by_key[k]["win_rate"] for k in keys]
            ranking[f"{prof}_{fam}"] = {
                "keys": keys, "static": xs, "empirical": ys,
                "spearman": _spearman(xs, ys)}
    sens = None
    if sensitivity:
        vs = [v for v in _variants()
              if v["key"] in ("r20_free_yaosheng", "r20_free_zhanji",
                              "r19_free_yaosheng", "r19_free_zhanji",
                              "human_yaosheng", "human_zhanji")]
        stasks = []
        for v in vs:
            for s in range(SEED_START_SENS, SEED_START_SENS + 20):
                stasks.append({
                    "key": v["key"], "profile": v["profile"],
                    "family": v["family"], "seed": s, "deck": v["deck"],
                    "opp": v["opp"], "budget": 80, "time_limit": 2.0,
                    "cache_path": str(cache_dir /
                                      f"sens_{v['key']}_{s}.json")})
        sres, pending = [], []
        for t in stasks:
            cp = Path(t["cache_path"])
            if cp.exists():
                sres.append(paths.read_json(cp))
            else:
                pending.append(t)
        if pending:
            if workers <= 1:
                sres += [_eval_task(t) for t in pending]
            else:
                ctx = mp.get_context("spawn")
                with ctx.Pool(processes=workers) as pool:
                    sres += list(pool.imap_unordered(_eval_task, pending,
                                                     chunksize=1))
        sens = {}
        for v in vs:
            rs = [r for r in sres if r["key"] == v["key"]]
            wins = sum(1 for r in rs if r["category"] == "win_confirmed")
            sens[v["key"]] = {
                "budget": 80, "time_limit": 2.0, "n": len(rs),
                "wins": wins, "win_rate": round(wins / len(rs), 6)
                if rs else None}
    out = {
        "manifest": man, "n_total": len(recs),
        "by_variant": by_key, "paired": paired, "ranking": ranking,
        "budget_sensitivity": sens,
        "records": recs,
        "elapsed_sec": round(time.perf_counter() - t0, 2),
        "note": ("fresh frozen acceptance; static calibration uses corrected "
                 "DB for human/R19 and final DB for R20 decks; no sample "
                 "dropped; paired tests by identical fresh seed"),
    }
    paths.write_json(paths.OUT / "validate_r20.json", out)
    return {k: v for k, v in out.items() if k != "records"}


def main(argv=None):
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--workers", type=int, default=18)
    a = p.parse_args(argv)
    print(json.dumps({"n_total": run_validation_r20(workers=a.workers)["n_total"]}))
    return 0
