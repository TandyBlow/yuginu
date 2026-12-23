"""R15 L: multi-opponent deck evaluation and orchestration."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
import os
import time

from . import common
from .interval_deck import evaluate_interval_deck
from .multi_opponent_analysis import _analyze
from .multi_opponent_config import (CAP, DECK_SIZE, HAND_SIZE, HOLDOUT, HORIZON,
                                    LP, OPPONENTS, POOL_L)


def _enumerate(pool=POOL_L, size=DECK_SIZE, cap=CAP):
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
    t0 = time.perf_counter()
    dc = dict(Counter(deck))
    vec = {}
    nodes = 0
    for name, opp in OPPONENTS.items():
        r = evaluate_interval_deck(
            dc, opp, hand_size=HAND_SIZE, horizon=HORIZON, lp=LP,
            self_rule="max", opp_rule="min")
        vec[name] = r["L"]
        nodes += r["nodes_used"]
    vals = list(vec.values())
    return {
        "deck": list(deck), "W": vec,
        "mean_W": round(sum(vals) / len(vals), 10),
        "min_W": min(vals), "max_W": max(vals),
        "support": sorted(set(deck)),
        "nodes": nodes,
        "elapsed_sec": round(time.perf_counter() - t0, 4),
    }


def _chunk(decks):
    return [_eval_one(d) for d in decks]



def run(out_dir=None, workers=None, verbose=True):
    out_dir = common.ensure_dir(out_dir or common.OUT_DIR)
    t0 = time.perf_counter()
    decks = _enumerate()
    workers = workers or min(8, os.cpu_count() or 4)
    chunks = [decks[i:i + 8] for i in range(0, len(decks), 8)]
    rows = []
    with ProcessPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(_chunk, ch) for ch in chunks]
        for fut in as_completed(futs):
            rows.extend(fut.result())
    rows.sort(key=lambda r: (-r["mean_W"], r["deck"]))
    analysis = _analyze(rows)
    out = {
        "schema": "r15_multi_opponent_v1",
        "config": {"pool": list(POOL_L), "deck_size": DECK_SIZE,
                   "cap": CAP, "legal_decks": len(decks),
                   "hand_size": HAND_SIZE, "horizon": HORIZON, "lp": LP,
                   "opponents": OPPONENTS, "holdout": HOLDOUT,
                   "self_rule": "max", "opp_rule": "min"},
        "elapsed_sec": round(time.perf_counter() - t0, 3),
        "rows": rows, "analysis": analysis,
    }
    common.write_json(out_dir / "multi_opponent.json", out)
    if verbose:
        print("multi-opponent decks=%d pareto=%d distinct_opt=%d elapsed=%.2fs" %
              (len(rows), analysis["pareto_front_size"],
               analysis["best_per_opponent_distinct_decks"],
               out["elapsed_sec"]))
    return out
