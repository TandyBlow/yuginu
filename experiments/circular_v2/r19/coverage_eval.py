"""Exact coverage evaluation, sampling comparison and incremental benchmarks."""
import argparse
import copy
import json
import math
import random
import time
import tracemalloc
from collections import Counter

from ..r16 import decks
from . import coverage as CV
from . import coverage_incremental as CI
from . import coverage_match as CM
from . import paths
from . import optimizer as OPT
from . import substitutes as S


def _active(tactics, extra_counts, include_random=False):
    out = []
    for t in tactics:
        if t.get("random_required") and not include_random:
            continue
        if t.get("extra_min") and any(
                int((extra_counts or {}).get(int(c), 0)) < int(n)
                for c, n in t["extra_min"].items()):
            continue
        out.append(t)
    return out


def sample_coverage(tactics, deck_counts, extra_counts=None, n=20000,
                    seed=1, hand_size=6, include_random=False):
    t0 = time.perf_counter()
    ts = _active(tactics, extra_counts, include_random)
    deck_list = [int(c) for c, cnt in deck_counts.items()
                 for _ in range(int(cnt))]
    rng = random.Random(seed)
    hits = 0
    for _ in range(int(n)):
        hand = Counter(rng.sample(deck_list, hand_size))
        ok = False
        for t in ts:
            for cl in t.get("clauses") or [t]:
                if CM.hand_clause_ok(cl, hand, deck_counts, extra_counts):
                    ok = True
                    break
            if ok:
                break
        if ok:
            hits += 1
    elapsed = round(time.perf_counter() - t0, 4)
    return {"n": int(n), "hits": hits, "p": hits / n if n else 0.0,
            "percent": round(100.0 * hits / n, 6) if n else 0.0,
            "ci95": paths.wilson(hits, n), "elapsed_sec": elapsed,
            "tactics": len(ts)}


def exact_coverage(tactics, deck_counts, extra_counts=None, include_random=False):
    eng = CV.CoverageEngine(tactics, include_random=include_random)
    r = eng.evaluate(deck_counts, extra_counts=extra_counts,
                     per_tactic=True)
    per = sum(v["numerator"] for v in r.get("per_tactic", {}).values())
    r["sum_per_tactic_numerator"] = per
    r["union_dedup_numerator"] = r["numerator"]
    r["overlap_numerator"] = per - r["numerator"]
    r["union_lt_sum"] = r["numerator"] < per
    return r


def sampling_comparison(tactics, deck_counts, extra_counts, ns=(1000, 10000,
                                                               50000)):
    exact = exact_coverage(tactics, deck_counts, extra_counts)
    out = {"exact": {k: exact[k] for k in (
        "numerator", "denominator", "probability", "percent",
        "sum_per_tactic_numerator", "union_dedup_numerator",
        "overlap_numerator", "union_lt_sum", "elapsed_sec", "profiles")}}
    tracemalloc.start()
    samples = []
    for n in ns:
        s = sample_coverage(tactics, deck_counts, extra_counts, n=n, seed=7)
        lo, hi = s["ci95"]
        s["abs_error_pp"] = round(abs(s["percent"] - exact["percent"]), 6)
        s["ci_contains_exact"] = bool(lo - 1e-9 <= exact["probability"]
                                      <= hi + 1e-9)
        samples.append(s)
    cur, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    out["samples"] = samples
    out["sampling_peak_mem_bytes"] = peak
    return out


def scalability_synthetic(ks=(2, 4, 6, 8, 10, 12)):
    """Time exact union coverage as distinct required cards K grows."""
    rows = []
    codes = list(range(900001, 900001 + 20))
    deck = Counter({c: 2 for c in codes})  # 40 cards, 20 distinct
    for k in ks:
        tactics = []
        for i in range(k):
            tactics.append({
                "tactic_id": f"S{i}",
                "clauses": [{"hand_min": {codes[i]: 1}},],
                "hand_min": {codes[i]: 1}, "random_required": False})
        t0 = time.perf_counter()
        r = CV.CoverageEngine(tactics).evaluate(deck)
        dt = time.perf_counter() - t0
        s = sample_coverage(tactics, deck, {}, n=20000, seed=3)
        rows.append({"k": k, "numerator": r["numerator"],
                     "percent": r["percent"], "profiles": r["profiles"],
                     "exact_sec": round(dt, 5), "sample_sec": s["elapsed_sec"],
                     "sample_percent": s["percent"]})
    return rows


def incremental_benchmark(profile, n_swaps=12, seed=11):
    tactics = OPT.load_profile_tactics(profile)
    key = OPT.PROFILES[profile]["deck_key"]
    base, extra_list = OPT.deck_counts(paths.DECKS[key])
    ec = Counter(extra_list)
    opt_path = paths.OUT / "deck_optimization.json"
    if opt_path.exists():
        try:
            od = paths.read_json(opt_path)["results"].get(f"{profile}_cap3")
            if od:
                base = Counter(od["best"]["counts"])
        except Exception:
            pass
    inc = CI.IncrementalCoverage(tactics, base, ec)
    rows = []
    errors = 0
    rng = random.Random(seed)
    fallback = 0
    for i in range(n_swaps):
        codes = [c for c, n in inc.deck.items() if n > 0]
        add_pool = S.v2_expand_pool(list(base.elements()))
        a = rng.choice(codes)
        b = rng.choice([c for c in add_pool if c != a])
        if inc.deck.get(b, 0) >= 3:
            continue
        t0 = time.perf_counter()
        r = inc.replace(a, b)
        inc_sec = time.perf_counter() - t0
        t1 = time.perf_counter()
        ex = CI.exact_recompute(tactics, inc.deck, ec)
        ex_sec = time.perf_counter() - t1
        ok = int(r["numerator"] == ex["numerator"])
        errors += (1 - ok)
        fallback += int(r.get("fallback") == "full")
        rows.append({
            "swap": [a, b], "fallback": r.get("fallback"),
            "inc_numerator": int(r["numerator"]),
            "exact_numerator": int(ex["numerator"]),
            "match": bool(ok), "inc_sec": round(inc_sec, 5),
            "exact_sec": round(ex_sec, 5),
            "speedup": round(ex_sec / max(inc_sec, 1e-9), 3)})
    # wrong-reuse counterexample: cached result for old deck after a swap
    old_num = None
    stale_detected = False
    wrong_reuse_diff = None
    if rows:
        saved_deck = dict(inc.deck)
        saved_result = dict(inc.result)
        inc.deck = dict(base)
        try:
            inc.replace(list(base)[0], list(base)[1])
        except CI.StaleCacheError:
            stale_detected = True
        inc.deck = saved_deck
        inc.result = saved_result
        old_num = saved_result.get("numerator")
        wrong_reuse_diff = abs((old_num or 0) - exact_coverage(
            tactics, Counter(base), ec)["numerator"])
    return {
        "profile": profile, "rows": rows, "errors": errors,
        "fallback_count": fallback, "cache_hits": inc.cache_hits,
        "inc_updates": inc.inc_updates, "full_updates": inc.full_updates,
        "stale_cache_error_raised": stale_detected,
        "wrong_reuse_counterexample": {
            "stale_numerator_used": old_num,
            "diff_vs_exact": wrong_reuse_diff},
        "mean_speedup": round(sum(r["speedup"] for r in rows) /
                              len(rows), 3) if rows else None,
        "min_inc_sec": min((r["inc_sec"] for r in rows), default=None),
        "max_inc_sec": max((r["inc_sec"] for r in rows), default=None),
    }


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args(argv)
    out = {"coverage": {}, "incremental": {}, "scalability": []}
    t0 = time.perf_counter()
    for profile in ("zhanji", "yaosheng"):
        tactics = OPT.load_profile_tactics(profile)
        key = OPT.PROFILES[profile]["deck_key"]
        base, extra_list = OPT.deck_counts(paths.DECKS[key])
        ec = Counter(extra_list)
        out["coverage"][profile] = sampling_comparison(
            tactics, base, ec)
        out["incremental"][profile] = incremental_benchmark(profile)
    out["scalability"] = scalability_synthetic()
    out["elapsed_sec"] = round(time.perf_counter() - t0, 2)
    paths.write_json(paths.OUT / "coverage_eval.json", out)
    print(json.dumps({
        "coverage": {k: {"exact_pct": v["exact"]["percent"],
                         "union_dedup": v["exact"]["union_dedup_numerator"],
                         "sum": v["exact"]["sum_per_tactic_numerator"],
                         "samples": [(s["n"], s["percent"], s["abs_error_pp"])
                                     for s in v["samples"]]}
                     for k, v in out["coverage"].items()},
        "incremental": {k: {"errors": v["errors"],
                            "mean_speedup": v["mean_speedup"],
                            "stale_detected": v["stale_cache_error_raised"]}
                        for k, v in out["incremental"].items()},
        "elapsed": out["elapsed_sec"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
