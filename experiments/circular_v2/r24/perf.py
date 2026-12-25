"""R24 performance and correctness measurements (P1 orchestrator)."""
import json
import time
from collections import Counter
from math import comb

from experiments.circular_v2.r231 import decks as DK

from . import paths
from . import perf_check as PC
from . import perf_measure as PM
from . import perf_util as PU
from . import prune_validate as PV


def run():
    t0 = time.perf_counter()
    deck = DK.load_deck("zhanji")
    real = paths.read_json(paths.OUT / "real_hands_r24.json")
    hands = [r["hand"] for r in real["natural"]["zhanji"][:10]]
    h0 = real["specified"]["zhanji"]["multiple_starters"]["hand"]
    ve = paths.read_json(paths.OUT / "virtual_experiments_r24.json")
    pv = PV.validate()
    out = {
        "schema": "r24_perf_v1",
        "single_card": PM.single(deck),
        "five_card": PM.five(deck, hands),
        "subsets_32": PM.subsets(deck, h0),
        "local_counterfactual": PM.local_cf(deck, h0),
        "candidate_gen_and_transition": PM.gen_transition(deck, h0),
        "memory": PM.memory(deck, h0),
        "cache_fresh_vs_shared": PM.cache(deck, hands),
        "budget_depth_compare": PM.budget(deck, hands),
        "dfs_vs_bfs": PC.algo(deck, hands[:5]),
        "determinism": PC.determinism(deck, h0),
        "order_sensitivity": PC.order(deck, h0),
        "worker_consistency": PC.workers(hands[:4]),
        "engine": PC.engine(deck, hands[0]),
        "small_env_exhaustive": {
            "virtual": ve.get("stats"),
            "prune": {k: pv.get(k) for k in ("passed", "pairs_dominated",
                                             "counterexamples", "scenarios")}},
        "unimplemented": {
            "requirement_cache": "not implemented; subsets reuse Solver "
                                 "expand cache only",
            "corpus_cache_r17": "R17 arena only used as timing reference"},
        "elapsed_s": round(time.perf_counter() - t0, 2)}
    n_ent = comb(40, 5)
    n_multi = PU.multiset_count(list(Counter(deck["main"]).values()), 5)
    per_hand = out["five_card"]["mean_ms"] / 1000.0
    per_32 = out["subsets_32"]["cold_cache_s"]
    out["estimate_40card"] = {
        "entity_hands": n_ent, "multiset_hands": n_multi,
        "per_hand_s": round(per_hand, 4),
        "full_entity_5card_s": round(n_ent * per_hand, 1),
        "full_multiset_5card_s": round(n_multi * per_hand, 1),
        "full_multiset_32subsets_s": round(n_multi * per_32, 1),
        "note": "per-hand = solver+conflicts+usage at depth2/budget60; "
                "32-subset = cold analyze_hand"}
    paths.write_json(paths.OUT / "hand_performance_r24.json", out)
    return out


if __name__ == "__main__":
    d = run()
    for k in ("single_card", "five_card", "subsets_32",
              "local_counterfactual", "candidate_gen_and_transition", "memory",
              "cache_fresh_vs_shared", "budget_depth_compare", "dfs_vs_bfs",
              "determinism", "order_sensitivity", "worker_consistency",
              "engine", "small_env_exhaustive", "estimate_40card",
              "elapsed_s"):
        v = d[k]
        if isinstance(v, dict):
            v = {kk: vv for kk, vv in v.items()
                 if kk not in ("rows", "features")}
        print(k, json.dumps(v, ensure_ascii=False, default=str))
