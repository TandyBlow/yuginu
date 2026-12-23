"""Deck optimizer over generic DeckConstraints (exact small, hill-climb large)."""
import json
import time

from ..r9 import probability
from ..r9.optimizer import CoverageCache, pareto_front
from .deck_constraints import DeckConstraints


def coverage_score_fn(routes, cache=None):
    cache = cache or CoverageCache()

    def fn(deck_counts):
        cov = cache.evaluate(routes, deck_counts)
        return {"numerator": cov["numerator"],
                "denominator": cov["denominator"],
                "percent": cov["percent"]}
    fn.cache = cache
    return fn


def _default_score(routes, cache=None):
    return coverage_score_fn(routes, cache)


def _primary(score):
    if isinstance(score, (int, float)):
        return score
    if "numerator" in score:
        return score["numerator"]
    if "score" in score:
        return score["score"]
    if "percent" in score:
        return score["percent"]
    raise ValueError("score dict needs numerator/score/percent")


def _rec(dc, vc, score):
    return {"variable_counts": {str(k): v for k, v in sorted(vc.items())},
            "variable_counts_int": dict(sorted(vc.items())),
            "deck_counts": {str(k): v for k, v in
                            sorted(dc.deck_counts(vc).items())},
            "score": score,
            "primary": _primary(score)}


def optimize_exhaustive(routes, dc, score_fn=None, top_k=20, limit=None):
    if not dc.feasible:
        raise ValueError("infeasible DeckConstraints")
    cache = CoverageCache()
    fn = score_fn or _default_score(routes, cache)
    t0 = time.perf_counter()
    top = []
    n = 0
    for vc in dc.enumerate_variable_counts(limit=limit):
        deck = dc.deck_counts(vc)
        score = fn(deck)
        n += 1
        rec = _rec(dc, vc, score)
        if len(top) < top_k:
            top.append(rec)
            top.sort(key=_sort_key)
        elif rec["primary"] > top[-1]["primary"]:
            top[-1] = rec
            top.sort(key=_sort_key)
    elapsed = time.perf_counter() - t0
    return {"candidate_count": n, "elapsed_sec": round(elapsed, 4),
            "routes": len(routes) if routes is not None else None,
            "top": top, "best": top[0] if top else None,
            "constraints": dc.to_dict(),
            "cache": {"hits": cache.hits, "misses": cache.misses}}


def _sort_key(rec):
    return (-rec["primary"],
            json.dumps(rec["variable_counts"], sort_keys=True))


def _seed(dc):
    lo = {c: dc.bounds[c][0] for c in dc.variable_codes}
    left = dc.variable_sum - sum(lo.values())
    vc = dict(lo)
    for c in dc.variable_codes:
        if left <= 0:
            break
        add = min(left, dc.bounds[c][1] - vc[c])
        vc[c] += add
        left -= add
    if left:
        raise ValueError("no feasible seed")
    return vc


def neighbors(dc, vc):
    cur = {c: int(vc.get(c, 0)) for c in dc.variable_codes}
    seen = set()
    for a in dc.variable_codes:
        if cur.get(a, 0) <= dc.bounds[a][0]:
            continue
        for b in dc.variable_codes:
            if a == b or cur.get(b, 0) >= dc.bounds[b][1]:
                continue
            nv = dict(cur)
            nv[a] -= 1
            nv[b] += 1
            key = tuple(sorted(nv.items()))
            if key in seen:
                continue
            seen.add(key)
            yield nv


def optimize_hill_climb(routes, dc, start_vc=None, score_fn=None,
                        max_rounds=30, max_evals=5000):
    if not dc.feasible:
        raise ValueError("infeasible DeckConstraints")
    cache = CoverageCache()
    fn = score_fn or _default_score(routes, cache)
    deck_cache = {}
    evals = 0

    def eval_vc(vc):
        nonlocal evals
        key = tuple(sorted(vc.items()))
        if key in deck_cache:
            return deck_cache[key]
        score = fn(dc.deck_counts(vc))
        evals += 1
        deck_cache[key] = score
        return score

    cur = dc.validate_variable(start_vc) if start_vc is not None else _seed(dc)
    cur_score = eval_vc(cur)
    rounds = []
    for rd in range(max_rounds):
        best_vc, best_score = cur, cur_score
        for nv in neighbors(dc, cur):
            if evals >= max_evals:
                break
            sc = eval_vc(nv)
            if _primary(sc) > _primary(best_score):
                best_vc, best_score = nv, sc
        if best_vc == cur:
            break
        cur, cur_score = best_vc, best_score
        rounds.append({"round": rd + 1, "primary": _primary(cur_score),
                       "score": cur_score,
                       "variable_counts": {str(k): v for k, v in
                                           sorted(cur.items())}})
    rec = _rec(dc, cur, cur_score)
    rec.update({"rounds": rounds, "evals": evals,
                "cache": {"hits": cache.hits, "misses": cache.misses},
                "constraints": dc.to_dict()})
    return rec


def optimize(routes, dc, mode="auto", exhaustive_limit=5000,
             start_vc=None, score_fn=None, top_k=20, max_rounds=30,
             max_evals=5000):
    if mode == "auto":
        mode = "exhaustive" if dc.count_size() <= exhaustive_limit \
            else "hill_climb"
    if mode == "exhaustive":
        res = optimize_exhaustive(routes, dc, score_fn=score_fn,
                                  top_k=top_k)
        res["mode"] = "exhaustive"
        return res
    res = optimize_hill_climb(routes, dc, start_vc=start_vc,
                              score_fn=score_fn, max_rounds=max_rounds,
                              max_evals=max_evals)
    res["mode"] = "hill_climb"
    return res


__all__ = ["coverage_score_fn", "optimize_exhaustive",
           "optimize_hill_climb", "optimize", "neighbors", "pareto_front"]
