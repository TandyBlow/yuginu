"""Edge-case checks for R9 denominator and cache formulas."""
import math
import random

from experiments.circular_v2.r9 import counterfactual, optimizer, probability

from audit_r9_common import DENOM


def denom_bug():
    deck = {1: 3, 9: 42}  # 45-card deck
    route = {"hand_min": {}, "deck_min": {}, "generic": []}
    res = counterfactual.study(deck, [route], cards=[1])
    true_draw = 1 - math.comb(42, 5) / math.comb(45, 5)
    from experiments.circular_v2.r9 import scenarios
    sc = scenarios.evaluate(deck, [route], starters=(1,))
    return {
        "deck_total": 45,
        "reported_base_coverage_percent": res["base_coverage_percent"],
        "reported_natural_draw_prob": res["cards"]["1"]["natural_draw_prob"],
        "true_natural_draw_prob": round(true_draw, 8),
        "scenarios_reported_s0_percent": sc["scenarios"]["s0_normal_opening"]["percent"],
        "reason": "counterfactual.py:9 and scenarios.py:8 hardcode C(40,5) "
                  "while enumerate_hand_states weights use C(deck_total,5).",
    }


def cache_bug():
    routes = [{"hand_min": {}, "deck_min": {}, "generic": [{"eligible": [1]}]}]
    cache = optimizer.CoverageCache()
    d40, d41 = {1: 1, 2: 39}, {1: 1, 2: 40}
    k40 = optimizer.coverage_key(routes, d40)
    k41 = optimizer.coverage_key(routes, d41)
    c40 = cache.evaluate(routes, d40)
    c41_cached = cache.evaluate(routes, d41)
    c41_direct = probability.coverage(routes, d41)
    return {
        "keys_equal": k40 == k41,
        "first_denominator": c40["denominator"],
        "second_cached_denominator": c41_cached["denominator"],
        "second_direct_denominator": c41_direct["denominator"],
        "second_cached_percent": c41_cached["percent"],
        "second_direct_percent": c41_direct["percent"],
        "reason": "coverage_key omits cards not in any generic eligibility "
                  "(sig empty), so total deck size is not keyed.",
    }


def bruteforce_check():
    rng = random.Random(1)
    mismatches = tested = 0
    for _ in range(200):
        deck = {c: rng.randint(0, 4) for c in (1, 2, 3, 4)}
        deck = {c: v for c, v in deck.items() if v > 0}
        if sum(deck.values()) < 5:
            continue
        routes = []
        for _j in range(rng.randint(1, 4)):
            hmin = {c: rng.randint(1, 2) for c in rng.sample(
                list(deck), rng.randint(0, min(2, len(deck))))}
            dmin = {c: rng.randint(1, 2) for c in rng.sample(
                list(deck), rng.randint(0, min(2, len(deck))))}
            gen = ([{"eligible": rng.sample(list(deck), rng.randint(1, len(deck)))}]
                   if rng.random() < 0.5 else [])
            routes.append({"hand_min": hmin, "deck_min": dmin, "generic": gen})
        tested += 1
        bf = probability.brute_force_coverage(routes, deck)
        got = probability.coverage(routes, deck)
        if (got["numerator"], got["denominator"]) != tuple(bf):
            mismatches += 1
    return {"cases": tested, "mismatches": mismatches}
