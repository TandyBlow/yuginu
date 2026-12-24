"""Measure R21 latency, throughput and memory metrics."""
import json
import time
import tracemalloc
from collections import Counter

from ..r16 import decks
from ..r20 import paths as P20
from . import library as L
from . import paths


def _bench_library():
    tracemalloc.start()
    t0 = time.perf_counter()
    lib = L.load_library()
    load_sec = time.perf_counter() - t0
    cur, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    deck = paths.ROOT / P20.DECKS["user_yaosheng"]
    dc, ec = L.deck_counts(str(deck))
    t0 = time.perf_counter()
    for _ in range(200):
        L.match_tactics([59581480, 12375297, 13597785, 56651978, 64491754,
                         97268402], dc, ec, lib)
    match_ms = (time.perf_counter() - t0) / 200 * 1000
    t0 = time.perf_counter()
    L.tactic_masses(lib, dc, ec)
    mass_ms = (time.perf_counter() - t0) * 1000
    return {"library_load_sec": round(load_sec, 4),
            "tactic_match_ms": round(match_ms, 4),
            "tactic_mass_ms": round(mass_ms, 3),
            "peak_memory_mb_library": round(peak / 1024 / 1024, 2),
            "n_tactics": len(lib)}


def _bench_decision():
    from ..r16.turns import prefix_to_turn
    from ..r17.arena import ArenaRunner
    from ..r17.backend import shared_corpus_instance
    from ..r19 import fairness as F
    from . import policy as POL
    corpus = shared_corpus_instance()
    deck = str(paths.ROOT / P20.DECKS["user_yaosheng"])
    opp = str(paths.ROOT / P20.DECKS["user_zhanji"])
    spec, meta = decks.build_initial_state(deck, opp, seed=5010,
                                           self_player=1)
    root = prefix_to_turn(spec, player=1, corpus=corpus).get("prefix") or []
    lib = L.load_library()
    dc, ec = L.deck_counts(deck)
    pol = POL.PublicPolicy(lib, selection="coverage",
                           tactic_mass=L.tactic_masses(lib, dc, ec))
    pol.set_deck(dc, ec)
    r = ArenaRunner(spec, mode="v2", corpus=corpus, extended=True,
                    prefix=root, stop_gc=True)
    try:
        p = r.prompt()
        legal, _ = r.legal(p)
        obs = F.public_observation_strict(r.snapshot2(), 1)
        sp, views, orig = F.sanitize_prompt_legal(p, legal, 1)
        t0 = time.perf_counter()
        n = 100
        for _ in range(n):
            pol2 = POL.PublicPolicy(lib, selection="coverage",
                                    tactic_mass=L.tactic_masses(lib, dc, ec))
            pol2.set_deck(dc, ec)
            pol2.choose(obs, sp, views, orig, [])
        ms = (time.perf_counter() - t0) / n * 1000
    finally:
        r.close()
    return {"first_decision_ms_incl_init": round(ms, 3)}


def _agg(path, key_fn):
    if not paths.Path(path).exists():
        return None
    doc = paths.read_json(path)
    vals = []
    for r in doc.get("records") or []:
        v = key_fn(r)
        if v is not None:
            vals.append(float(v))
    if not vals:
        return None
    return {"n": len(vals), "mean": round(sum(vals) / len(vals), 4),
            "median": round(sorted(vals)[len(vals) // 2], 4),
            "max": round(max(vals), 4), "total": round(sum(vals), 2)}


def run_performance(workers=12):
    t0 = time.perf_counter()
    out = {"library": _bench_library(), "decision": _bench_decision()}
    rev = paths.OUT / "revaluation_records.json"
    if rev.exists():
        recs = paths.read_json(rev).get("records") or []

        def by_mode(mode):
            rs = [r for r in recs if r.get("mode") == mode]
            vals = [r.get("elapsed_sec") for r in rs if r.get("elapsed_sec")]
            if not vals:
                return None
            return {"n": len(vals), "mean": round(sum(vals) / len(vals), 4),
                    "max": round(max(vals), 3)}
        out["latency_by_mode_from_revaluation"] = {
            m: by_mode(m) for m in ("P0_h1", "P1_direct", "P2_plan",
                                    "P3_plan_repair", "P5_online")}
    jdir = paths.OUT / "joint"
    for prof in ("yaosheng", "zhanji"):
        p = jdir / f"{prof}_joint_optimization.json"
        if p.exists():
            d = paths.read_json(p)
            out[f"optimization_cost_{prof}"] = {
                "total_sec": d.get("elapsed_sec"),
                "round_optimizer_sec": [
                    (r.get("optimizer") or {}).get("elapsed_sec")
                    for r in d.get("rounds") or []],
                "final_online_mean_elapsed":
                    (d.get("final_online") or {}).get("mean_elapsed")}
    acc = paths.OUT / "acceptance_r21.json"
    if acc.exists():
        d = paths.read_json(acc)
        p5 = (d.get("results") or {}).get("P5_online__main") or {}
        if p5:
            mean = sum((v.get("mean_elapsed") or 0) for v in p5.values()) / \
                len(p5)
            out["acceptance_throughput"] = {
                "workers": workers,
                "hands_per_sec_single_core": round(1 / mean, 3)
                if mean else None,
                "hands_per_sec_pool_est": round(workers / mean, 2)
                if mean else None,
                "mean_elapsed_per_hand": round(mean, 3)}
    out["db_size_tactics"] = len(L.load_library())
    out["elapsed_sec"] = round(time.perf_counter() - t0, 2)
    paths.write_json(paths.OUT / "performance_r21.json", out)
    return out


def main(argv=None):
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--workers", type=int, default=12)
    a = p.parse_args(argv)
    print(json.dumps(run_performance(workers=a.workers), ensure_ascii=False,
                     indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
