"""Exact-enumeration / cached deck optimizer over archetype variable counts."""
import json
import math
import time
from collections import Counter, defaultdict

from ..r8 import core
from . import constraints, deck_config, probability, specs


def _route_indiv(routes):
    indiv = set()
    for r in routes:
        indiv |= set(probability.route_hand_min(r))
        indiv |= set(probability.route_deck_min(r))
    return sorted(indiv)


def coverage_key(routes, deck_counts):
    d = Counter({int(k): int(v) for k, v in dict(deck_counts).items()
                 if int(v) > 0})
    indiv = _route_indiv(routes)
    elig_conds = []
    for r in routes:
        for g in probability.route_generic(r):
            elig_conds.append(set(int(x) for x in g.get("eligible", ())))
    others = [c for c in sorted(d) if c not in set(indiv)]
    bucket_totals = defaultdict(int)
    for c in others:
        sig = tuple(i for i, e in enumerate(elig_conds) if c in e)
        if sig:
            bucket_totals[sig] += d[c]
    return (tuple((c, d.get(c, 0)) for c in indiv),
            tuple(sorted(bucket_totals.items())))


class CoverageCache:
    def __init__(self):
        self.cache = {}
        self.hits = 0
        self.misses = 0

    def evaluate(self, routes, deck_counts):
        key = coverage_key(routes, deck_counts)
        if key in self.cache:
            self.hits += 1
            return self.cache[key]
        self.misses += 1
        val = probability.coverage(routes, deck_counts)
        self.cache[key] = val
        return val


def optimize(routes, part, fixed_extra_counts=None, subset=False,
             max_copies=deck_config.MAX_COPIES, top_k=20, progress_every=0):
    if subset:
        sub = deck_config.subset_config(part)
        codes = sub["variable_codes"]
        target_sum = sub["variable_sum"]
        fixed_extra_counts = dict(fixed_extra_counts or {})
        fixed_extra_counts.update(sub["excluded_fixed"])
    else:
        codes = part["variable_codes"]
        target_sum = deck_config.variable_target_sum(part)
        fixed_extra_counts = dict(fixed_extra_counts or {})
    cache = CoverageCache()
    top = []
    n = 0
    t0 = time.perf_counter()
    for vc in deck_config.enumerate_variable_counts(codes, target_sum, max_copies):
        dc = deck_config.deck_counts(part, vc, fixed_extra_counts)
        cov = cache.evaluate(routes, dc)
        n += 1
        score = cov["numerator"]
        rec = {"variable_counts": vc, "deck_counts": dc,
               "numerator": cov["numerator"], "percent": cov["percent"]}
        if len(top) < top_k:
            top.append(rec)
            top.sort(key=lambda x: (-x["numerator"], json.dumps(x["variable_counts"],
                                                                sort_keys=True)))
        elif score > top[-1]["numerator"]:
            top[-1] = rec
            top.sort(key=lambda x: (-x["numerator"], json.dumps(x["variable_counts"],
                                                                sort_keys=True)))
        if progress_every and n % progress_every == 0:
            print(f"progress {n} best={top[0]['percent'] if top else 0:.4f}%")
    elapsed = time.perf_counter() - t0
    return {
        "candidate_count": n,
        "elapsed_sec": round(elapsed, 4),
        "cache": {"hits": cache.hits, "misses": cache.misses,
                  "size": len(cache.cache)},
        "routes": len(routes),
        "top": top,
        "best": top[0] if top else None,
        "subset": bool(subset),
        "fixed_extra_counts": fixed_extra_counts,
    }


def _neighbors(vc, codes, max_copies=deck_config.MAX_COPIES):
    out = []
    cur = {int(c): int(vc.get(c, 0)) for c in codes}
    for a in codes:
        if cur.get(a, 0) <= 0:
            continue
        for b in codes:
            if a == b or cur.get(b, 0) >= max_copies:
                continue
            nv = dict(cur)
            nv[a] -= 1
            nv[b] += 1
            out.append(nv)
    return out


def hill_climb(routes, part, start_var_counts, fixed_extra_counts=None,
               max_copies=deck_config.MAX_COPIES, max_rounds=30,
               max_evals=5000):
    codes = part["variable_codes"]
    fixed_extra_counts = dict(fixed_extra_counts or {})
    cache = CoverageCache()
    cur = {int(c): int(start_var_counts.get(c, 0)) for c in codes}
    if sum(cur.values()) != deck_config.variable_target_sum(part):
        raise ValueError("start counts do not sum to variable target")
    cur_cov = cache.evaluate(
        routes, deck_config.deck_counts(part, cur, fixed_extra_counts))
    evals = 1
    rounds = []
    for rd in range(max_rounds):
        best = (cur_cov["numerator"], cur, cur_cov)
        for nv in _neighbors(cur, codes, max_copies):
            if evals >= max_evals:
                break
            cov = cache.evaluate(
                routes, deck_config.deck_counts(part, nv, fixed_extra_counts))
            evals += 1
            if cov["numerator"] > best[0]:
                best = (cov["numerator"], nv, cov)
        if best[1] == cur:
            break
        cur, cur_cov = best[1], best[2]
        rounds.append({"round": rd + 1, "percent": cur_cov["percent"],
                       "variable_counts": cur})
    t0 = time.perf_counter()
    return {
        "variable_counts": cur,
        "deck_counts": deck_config.deck_counts(part, cur, fixed_extra_counts),
        "coverage": cur_cov,
        "rounds": rounds,
        "evals": evals,
        "cache": {"hits": cache.hits, "misses": cache.misses},
    }


def evaluate_deck_goals(deck_counts, goal_routes, cache=None):
    cache = cache or CoverageCache()
    out = {}
    for gname, routes in goal_routes.items():
        out[gname] = cache.evaluate(routes, deck_counts)
    return out


def pareto_front(rows, keys):
    """Non-dominated rows maximizing all numeric keys."""
    kept = []
    for i, r in enumerate(rows):
        vals = tuple(r[k] for k in keys)
        dom = False
        for j, s in enumerate(rows):
            if i == j:
                continue
            sv = tuple(s[k] for k in keys)
            if all(a >= b for a, b in zip(sv, vals)) and any(
                    a > b for a, b in zip(sv, vals)):
                dom = True
                break
        if not dom:
            kept.append(r)
    return kept
