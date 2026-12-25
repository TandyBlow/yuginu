"""Helpers for R25.4 corrected pool validation."""
import time
from collections import Counter

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r254 import pool_candidates as PC
from experiments.circular_v2.r254 import profile as PR, relations as REL
from experiments.circular_v2.r255 import paths as P, planner as PL
from experiments.circular_v2.r255 import pool_stages as ST

def _frozen():
    pools = P.read_json(P.R254_OUT / "cross_archetype_pools.json")
    results = P.read_json(P.R254_OUT / "cross_archetype_results.json")
    return pools, results


def frozen_legacy_stats(res):
    cands = res.get("candidates") or []
    attempted = [c for c in cands if c.get("engine_verification")]
    never = [c for c in cands if not c.get("engine_verification")]
    statuses = Counter()
    n_compiled_sum = 0
    solver_ok = Counter()
    for c in attempted:
        ev = c.get("engine_verification") or {}
        sts = ev.get("statuses") or []
        statuses[tuple(sts)] += 1
        n_compiled_sum += int(ev.get("n_compiled") or 0)
        solver_ok[bool(ev.get("solver_ok"))] += 1
    return {
        "candidates_total": len(cands),
        "old_attempted": len(attempted),
        "old_never_attempted": len(never),
        "old_attempted_paths": dict(Counter(c.get("path") for c in attempted)),
        "old_never_paths": dict(Counter(c.get("path") for c in never)),
        "old_engine_verified_list_len": len(res.get("engine_verified_candidates") or []),
        "old_attempt_statuses": {"|".join(k) or "<empty>": v
                                 for k, v in statuses.items()},
        "old_attempt_n_compiled_sum": n_compiled_sum,
        "old_attempt_solver_ok": {str(k): v for k, v in solver_ok.items()},
        "old_predicate_note": (
            "R25.4 discover_pool.py: if r.get('statuses'): verified.append(...) "
            "counts any non-empty status list as success. Attempted records in "
            "this pool: %d; status lists: %s. Non-empty failure/model statuses "
            "such as engine_unverified/witness_hand_missing/model_infeasible "
            "would be miscounted as success by that predicate." % (
                len(attempted),
                "|".join(sorted("|".join(k) or "<empty>"
                                for k in statuses)) or "<none>")),
    }


def regenerate(pool_rec):
    cids = [int(c) for c in pool_rec["cids"]]
    main = [c for c in cids if not C.is_extra(c)]
    extra = [c for c in cids if C.is_extra(c)]
    deck = {"main": main, "extra": extra, "side": []}
    t0 = time.time()
    graph = REL.build_graph(deck)
    profiles = {c: PR.profile(c) for c in cids}
    series = PC._series(profiles)
    rel = PC._rel_candidates(graph, profiles, series)
    chain = PC._chain_candidates(graph, profiles, series)
    hyper = PC._hyper_candidates(graph, profiles, series)
    raw = rel + chain + hyper
    deduped = PC._dedupe(raw)
    return {
        "deduped": deduped, "raw_count": len(raw),
        "builder_counts": {"supply_demand": len(rel), "chain": len(chain),
                           "hyper": len(hyper)},
        "graph_stats": graph["stats"],
        "raw_duplicate_count": len(raw) - len(deduped),
        "regen_sec": round(time.time() - t0, 2),
    }


def _engine_budget_recorder(limit):
    return {"limit": int(limit), "used": 0, "exhausted": False}


def _plan_attempt(cand, opts, planner_opts):
    cards = [int(c) for c in cand.get("cards") or ()]
    if cand.get("path") == "A_hyperedge_materials":
        return {"plans": [], "attempted_starters": [],
                "reason": "extra_material_not_hand_executable"}
    starters = []
    if len(cards) <= 2:
        starters = list(cards)
    else:
        starters = ST.starter_card(cand) + cards[:1]
    seen, plans, tried = set(), [], []
    per_start = int(opts.get("per_starter_plan_limit") or 1)
    for s in starters:
        if s in seen:
            continue
        seen.add(s)
        tried.append(s)
        r = PL.plan_from_start([s], cards, planner_opts)
        for p in r.get("plans") or ():
            key = (tuple((x.get("op"), x.get("card"), x.get("effect"),
                          tuple(x.get("search") or ()),
                          tuple(x.get("targets") or ()))
                         for x in p.get("steps") or ()),
                   tuple(p.get("payoffs") or ()))
            if key not in {k for k, _ in plans}:
                plans.append((key, p))
        if len(plans) >= per_start:
            break
    return {"plans": [p for _, p in plans], "attempted_starters": tried,
            "reason": None if plans else "no_plan_from_candidate"}


