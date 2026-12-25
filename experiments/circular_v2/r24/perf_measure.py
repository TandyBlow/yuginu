"""Core per-operation timing measurements for R24."""
import time
import tracemalloc

from experiments.circular_v2.r23 import actions as AC

from . import conflicts as CF
from . import counterfactual as CFT
from . import model as MD
from . import perf_util as PU
from . import solver as SV
from . import transition as TR
from . import usage as US

SINGLE = (36521307, 27182739, 17946349, 14558127, 23434538, 14025912)


def single(deck):
    rows = []
    for c in SINGLE:
        res, _, dt = PU.solve_timed(deck, [c])
        rows.append({"cid": c, "ms": round(dt * 1000, 2),
                     **PU.hand_features(res)})
    return {"rows": rows,
            "mean_ms": round(sum(r["ms"] for r in rows) / len(rows), 2)}


def five(deck, hands):
    rows = []
    for h in hands:
        t0 = time.perf_counter()
        res, st, _ = PU.solve_timed(deck, h)
        CF.analyze(st, solver=SV.Solver(choice_cap=1))
        US.analyze_usage(res, st, max_records=4)
        dt = time.perf_counter() - t0
        f = PU.hand_features(res)
        rows.append({"ms": round(dt * 1000, 1), "nodes": res["nodes"],
                     "nps": round(res["nodes"] / max(dt, 1e-6), 1),
                     "effective": f["effective"], "cap_count": f["cap_count"],
                     "truncated": res["truncated"]})
    n = len(rows)
    return {"rows": rows,
            "mean_ms": round(sum(r["ms"] for r in rows) / n, 1),
            "mean_nodes": round(sum(r["nodes"] for r in rows) / n, 1),
            "mean_nps": round(sum(r["nps"] for r in rows) / n, 1)}


def subsets(deck, hand):
    out = {}
    t0 = time.perf_counter()
    a = CFT.analyze_hand(deck, hand)
    out["cold_cache_s"] = round(time.perf_counter() - t0, 3)
    out["cold_nodes"] = a["total_nodes"]
    out["cold_cache_hits"] = a["cache_hits"]
    sv = SV.Solver(choice_cap=1)
    t0 = time.perf_counter()
    CFT.analyze_hand(deck, hand, solver=sv)
    t1 = time.perf_counter()
    a2 = CFT.analyze_hand(deck, hand, solver=sv)
    out["warm_same_solver_s"] = round(time.perf_counter() - t1, 3)
    out["warm_hits"] = a2["cache_hits"]
    out["warm_cache_size"] = len(sv.expand_cache)
    a3 = CFT.analyze_hand(deck, hand, cache=False)
    out["no_cache_s"] = round(time.perf_counter() - t1, 3)
    out["no_cache_hits"] = a3["cache_hits"]
    out["all_32_computed"] = a["all_32_computed"]
    return out


def local_cf(deck, hand):
    full = CFT.eval_subset(deck, hand)
    times = []
    for i in range(len(hand)):
        sub = hand[:i] + hand[i + 1:]
        t0 = time.perf_counter()
        CFT.eval_subset(deck, sub)
        times.append((time.perf_counter() - t0) * 1000)
    return {"full_cap": full["cap_count"],
            "full_effective": full["effective"],
            "remove_one_ms": [round(x, 2) for x in times],
            "mean_ms": round(sum(times) / len(times), 2)}


def gen_transition(deck, hand):
    st = MD.build_state(deck, hand)
    acts = AC.enumerate_actions(st)
    t0 = time.perf_counter()
    for _ in range(20):
        AC.enumerate_actions(st)
    gen_us = (time.perf_counter() - t0) / 20 * 1e6
    t0 = time.perf_counter()
    outs = None
    for _ in range(20):
        outs = TR.step(st, acts[0])
    step_ms = (time.perf_counter() - t0) / 20 * 1000
    mids = []
    for a in acts:
        for o in TR.step(st, a):
            mids.append(o["state"])
    t0 = time.perf_counter()
    mid_counts = []
    for m in mids:
        mid_counts.append(len(AC.enumerate_actions(m)))
    mid_us = (time.perf_counter() - t0) / max(len(mids), 1) * 1e6
    return {"initial_actions": len(acts), "gen_init_us": round(gen_us, 1),
            "gen_mid_us": round(mid_us, 1),
            "mid_actions_mean": round(sum(mid_counts) / max(len(mid_counts), 1),
                                      1),
            "mid_actions_max": max(mid_counts or [0]),
            "step_ms": round(step_ms, 2), "successors": len(outs),
            "n_mid_states": len(mids)}


def memory(deck, hand):
    tracemalloc.start()
    res, st, _ = PU.solve_timed(deck, hand)
    US.analyze_usage(res, st, max_records=4)
    cur, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    tracemalloc.start()
    CFT.analyze_hand(deck, hand)
    cur2, peak2 = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return {"five_card_peak_mb": round(peak / 1e6, 2),
            "five_card_retained_mb": round(cur / 1e6, 2),
            "subsets_peak_mb": round(peak2 / 1e6, 2),
            "subsets_retained_mb": round(cur2 / 1e6, 2)}


def cache(deck, hands):
    fresh_e, fresh_n = 0.0, 0
    for h in hands:
        res, _, dt = PU.solve_timed(deck, h)
        fresh_e += dt
        fresh_n += res["nodes"]
    sv = SV.Solver(choice_cap=1)
    shared_e, shared_n, h0 = 0.0, 0, sv.cache_hits
    for h in hands:
        res, _, dt = PU.solve_timed(deck, h, solver=sv)
        shared_e += dt
        shared_n += res["nodes"]
    hits = sv.cache_hits - h0
    size = len(sv.expand_cache)
    return {"fresh_s": round(fresh_e, 3), "fresh_nodes": fresh_n,
            "shared_s": round(shared_e, 3), "shared_nodes": shared_n,
            "cache_hits": hits, "cache_entries": size,
            "hit_rate": round(hits / max(hits + size, 1), 3)}


def budget(deck, hands):
    out = {}
    for label, d, b in (("d2b60", 2, 60), ("d3b150", 3, 150)):
        rows = []
        for h in hands:
            res, _, dt = PU.solve_timed(deck, h, depth=d, budget=b)
            rows.append({"ms": dt * 1000, "nodes": res["nodes"],
                         "truncated": res["truncated"],
                         **PU.hand_features(res)})
        out[label] = {
            "mean_ms": round(sum(r["ms"] for r in rows) / len(rows), 1),
            "mean_nodes": round(sum(r["nodes"] for r in rows) / len(rows), 1),
            "effective": sum(1 for r in rows if r["effective"]),
            "mean_cap": round(sum(r["cap_count"] for r in rows) / len(rows), 2),
            "budget_exhausted": sum(1 for r in rows
                                    if r["truncated"]["budget"]),
            "depth_exhausted": sum(1 for r in rows if r["truncated"]["depth"])}
    return out
