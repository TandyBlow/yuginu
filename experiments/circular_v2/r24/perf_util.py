"""Helpers for R24 performance and correctness measurements."""
import hashlib
import json
import time

from . import model as MD
from . import paths
from . import solver as SV


def solve_timed(deck, hand, depth=2, budget=60, solver=None, cap=1,
                algo="dfs"):
    st = MD.build_state(deck, hand)
    sv = solver or SV.Solver(choice_cap=cap)
    fn = sv.dfs if algo == "dfs" else sv.bfs
    t0 = time.perf_counter()
    res = fn(st, depth=depth, budget=budget)
    return res, st, time.perf_counter() - t0


def multiset_count(counts, k=5):
    dp = [0] * (k + 1)
    dp[0] = 1
    for n in counts:
        nd = [0] * (k + 1)
        for s in range(k + 1):
            if not dp[s]:
                continue
            for x in range(0, min(int(n), k - s) + 1):
                nd[s + x] += dp[s]
        dp = nd
    return dp[k]


def json_hash(obj):
    blob = json.dumps(obj, ensure_ascii=False, sort_keys=True,
                      default=str).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def sig_set(res):
    from experiments.circular_v2.r231 import canon
    return sorted(canon.canon_sig(r["state"]) for r in res.get("records") or ())


def hand_features(res):
    recs = [r for r in res.get("records") or ()
            if not r.get("path_stochastic")]
    return {"nodes": res["nodes"],
            "effective": any(r["capability"]["effective"] for r in recs),
            "cap_count": max((r["capability"]["cap_count"] for r in recs),
                             default=0)}


def _worker_hand(args):
    """Top-level worker: solve one hand and return features."""
    from experiments.circular_v2.r231 import decks as DK
    deck_name, hand = args
    deck = DK.load_deck(deck_name)
    st = MD.build_state(deck, hand)
    res = SV.Solver(choice_cap=1).dfs(st, depth=2, budget=60)
    f = hand_features(res)
    f["hand"] = list(hand)
    return f


def write_out(name, obj):
    paths.write_json(paths.OUT / name, obj)
    return obj
