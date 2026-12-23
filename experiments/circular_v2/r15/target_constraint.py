"""R15 M: target-card constrained deck optimization and feasibility curve."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
import os
import time

from . import common
from .ref_solver import evaluate_opening
from .target_detail import detail

POOL_M = ("target", "core_a", "core_b", "core_search", "core_ss", "res", "neg")
DECK_SIZE, CAP = 6, 2
HAND_SIZE, HORIZON, LP = 3, 3, 2000
OPPONENT = {"res": 2, "draw2": 2}
NEG_OPPONENT = {"res": 2, "draw2": 1, "neg": 1}
Q_VALUES = (0.0, 0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.50)
TOL = 1e-9


def _enumerate(pool=POOL_M, size=DECK_SIZE, cap=CAP):
    out = []

    def rec(i, left, cur):
        if i == len(pool) - 1:
            if left <= cap:
                d = dict(cur)
                if left:
                    d[pool[i]] = left
                out.append(tuple(sorted(x for k, n in d.items()
                                        for x in [k] * n)))
            return
        for c in range(min(cap, left) + 1):
            if c:
                cur[pool[i]] = c
            rec(i + 1, left - c, cur)
            cur.pop(pool[i], None)

    rec(0, size, {})
    return sorted(set(out))


def _eval_one(deck):
    dc = dict(Counter(deck))
    t0 = time.perf_counter()
    r = evaluate_opening(dc, OPPONENT, hand_size=HAND_SIZE, horizon=HORIZON,
                         lp=LP, self_policy="optimal", opp_policy="minimax")
    return {
        "deck": list(deck), "W": round(r["p_self_win"], 10),
        "p_target_resolved": round(r["p_target_resolved"], 10),
        "p_unresolved": round(r["p_unresolved"], 10),
        "outcomes": {k: round(r[k], 10) for k in
                     ("p_self_win", "p_opp_win", "p_draw",
                      "p_unresolved", "p_target_resolved")},
        "target_copies": deck.count("target"),
        "core_a": deck.count("core_a"), "core_b": deck.count("core_b"),
        "core_ss": deck.count("core_ss"),
        "core_search": deck.count("core_search"),
        "reachable_route": ("target" in deck and "core_a" in deck and
                            "core_b" in deck),
        "elapsed_sec": round(time.perf_counter() - t0, 4),
    }


def _chunk(decks):
    return [_eval_one(d) for d in decks]



def _analyze(rows):
    free = max(rows, key=lambda r: (r["W"], r["deck"]))
    forced = [r for r in rows if r["target_copies"] >= 1]
    forced_best = max(forced, key=lambda r: (r["W"], r["deck"])) if forced else None
    route = [r for r in rows if r["reachable_route"]]
    route_best = max(route, key=lambda r: (r["W"], r["deck"])) if route else None
    curve = []
    selected = {}
    for q in Q_VALUES:
        feas = [r for r in rows if r["p_target_resolved"] >= q - TOL]
        if not feas:
            curve.append({"q": q, "feasible": False, "best_W": None,
                          "opportunity_cost": None})
            continue
        best = max(feas, key=lambda r: (r["W"], r["p_target_resolved"],
                                        r["deck"]))
        curve.append({
            "q": q, "feasible": True, "best_W": best["W"],
            "p_target_resolved": best["p_target_resolved"],
            "deck": best["deck"], "target_copies": best["target_copies"],
            "opportunity_cost": round(free["W"] - best["W"], 10),
            "n_feasible_decks": len(feas),
        })
        selected[tuple(best["deck"])] = best
    selected[tuple(free["deck"])] = free
    if forced_best:
        selected[tuple(forced_best["deck"])] = forced_best
    if route_best:
        selected[tuple(route_best["deck"])] = route_best
    details = [detail(d, OPPONENT, NEG_OPPONENT, HAND_SIZE, HORIZON, LP) for d in sorted(selected)]
    return {
        "free_optimum": free,
        "forced_target_optimum": forced_best,
        "reachable_route_optimum": route_best,
        "constraint_curve": curve,
        "max_p_target_resolved": max(r["p_target_resolved"] for r in rows),
        "details": details,
    }


def run(out_dir=None, workers=None, verbose=True):
    out_dir = common.ensure_dir(out_dir or common.OUT_DIR)
    t0 = time.perf_counter()
    decks = _enumerate()
    workers = workers or min(8, os.cpu_count() or 4)
    chunks = [decks[i:i + 6] for i in range(0, len(decks), 6)]
    rows = []
    with ProcessPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(_chunk, ch) for ch in chunks]
        for fut in as_completed(futs):
            rows.extend(fut.result())
    rows.sort(key=lambda r: (-r["W"], r["deck"]))
    analysis = _analyze(rows)
    out = {
        "schema": "r15_target_constraint_v1",
        "config": {"pool": list(POOL_M), "deck_size": DECK_SIZE,
                   "cap": CAP, "legal_decks": len(decks),
                   "hand_size": HAND_SIZE, "horizon": HORIZON, "lp": LP,
                   "opponent": OPPONENT, "negation_opponent": NEG_OPPONENT,
                   "self_policy": "optimal", "opp_policy": "minimax",
                   "route_condition": "target>=1 & core_a>=1 & core_b>=1"},
        "elapsed_sec": round(time.perf_counter() - t0, 3),
        "rows": rows, "analysis": analysis,
    }
    common.write_json(out_dir / "target_constraint.json", out)
    if verbose:
        a = analysis
        print("target decks=%d free=%.4f forced=%.4f route=%.4f maxP=%.4f el=%.2fs" %
              (len(rows), a["free_optimum"]["W"],
               a["forced_target_optimum"]["W"] if a["forced_target_optimum"] else -1,
               a["reachable_route_optimum"]["W"] if a["reachable_route_optimum"] else -1,
               a["max_p_target_resolved"], out["elapsed_sec"]))
    return out
