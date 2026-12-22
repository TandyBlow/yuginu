"""Exact multivariate-hypergeometric opening stats and weighted sampling."""
from collections import Counter
from functools import lru_cache
from math import comb, sqrt
import random

from ..r4.openings import opening_multisets, probability
from ..card_data import FILLERS


@lru_cache(maxsize=32)
def _dist(key, hand_size):
    deck = []
    for code, n in key:
        deck.extend([code] * n)
    hands, weights, total = [], [], 0
    for hand, weight in opening_multisets(deck, hand_size):
        hands.append(hand)
        weights.append(weight)
        total += weight
    return tuple(hands), tuple(weights), total


def distribution(deck, hand_size=5):
    key = tuple(sorted(Counter(deck).items()))
    return _dist(key, hand_size)


def p_at_least_one(deck, code, hand_size=5):
    total = len(deck)
    n = deck.count(code)
    if total < hand_size or n <= 0:
        return 0.0
    return 1.0 - comb(total - n, hand_size) / comb(total, hand_size)


def p_any_codes(deck, codes, hand_size=5):
    total = len(deck)
    hits = sum(deck.count(c) for c in set(codes))
    if hits <= 0 or total < hand_size:
        return 0.0
    if total - hits < hand_size:
        return 1.0
    return 1.0 - comb(total - hits, hand_size) / comb(total, hand_size)


def p_exactly(deck, code, k, hand_size=5):
    total, n = len(deck), deck.count(code)
    if k < 0 or k > min(n, hand_size) or total - n < hand_size - k:
        return 0.0
    return comb(n, k) * comb(total - n, hand_size - k) / comb(total, hand_size)


def p_duplicate_any(deck, hand_size=5):
    hands, weights, total = distribution(deck, hand_size)
    return sum(w for h, w in zip(hands, weights)
               if any(v >= 2 for v in Counter(h).values())) / total


def p_duplicate_code(deck, code, hand_size=5):
    return sum(p_exactly(deck, code, k, hand_size) for k in range(2, hand_size + 1))


def summarize(deck, hand_size=5):
    hands, weights, total = distribution(deck, hand_size)
    counts = Counter(deck)
    return {
        "deck_size": len(deck), "distinct_cards": len(counts),
        "distinct_multisets": len(hands), "physical_hands": comb(len(deck), hand_size)
        if len(deck) >= hand_size else 0,
        "weight_sum": total, "normalized_sum": total / comb(len(deck), hand_size)
        if len(deck) >= hand_size else 0.0,
        "p_duplicate_any": round(p_duplicate_any(deck, hand_size), 6),
        "copy_counts": dict(sorted(counts.items())),
    }


def copy_probability_table(code, total_cards=40, hand_size=5):
    out = {}
    for n in range(0, 4):
        deck = [code] * n + [1] * (total_cards - n)
        out[str(n)] = {
            "at_least_one": round(p_at_least_one(deck, code, hand_size), 6),
            "exactly": {str(k): round(p_exactly(deck, code, k, hand_size), 6)
                        for k in range(0, min(n, hand_size) + 1)},
            "duplicate": round(p_duplicate_code(deck, code, hand_size), 6),
        }
    return out


def _draw(hands, weights, n, rng):
    return rng.choices(hands, weights=weights, k=n)


def sample_openings(deck, n, seed, hand_size=5, strata=None):
    """PPS sampling from the exact multiset distribution; optional strata key.

    strata: {"key": name, "fn": callable(hand)->str} or None.
    Returns list of dicts with hand, weight, prob, stratum.
    """
    hands, weights, total = distribution(deck, hand_size)
    rng = random.Random(seed)
    if not strata:
        idx = rng.choices(range(len(hands)), weights=weights, k=n)
        return [{"hand": list(hands[i]), "weight": weights[i],
                 "prob": weights[i] / total, "stratum": "all"} for i in idx]
    fn = strata["fn"]
    groups = {}
    for i, h in enumerate(hands):
        groups.setdefault(fn(h), []).append(i)
    mass = {k: sum(weights[i] for i in idxs) / total for k, idxs in groups.items()}
    alloc = {k: int(round(n * m)) for k, m in mass.items()}
    while sum(alloc.values()) < n:
        k = max(mass, key=lambda x: mass[x] * n - alloc[x])
        alloc[k] += 1
    while sum(alloc.values()) > n:
        k = max(alloc, key=lambda x: alloc[x] - mass[x] * n)
        if alloc[k] > 0:
            alloc[k] -= 1
        else:
            break
    out = []
    for k in sorted(groups):
        idxs = groups[k]
        if not alloc[k]:
            continue
        wsub = [weights[i] for i in idxs]
        picked = _draw(idxs, wsub, alloc[k], rng)
        for i in picked:
            h, w = hands[i], weights[i]
            out.append({"hand": list(h), "weight": w, "prob": w / total,
                        "stratum": k, "stratum_mass": mass[k]})
    return out


def wilson(p, n, z=1.96):
    if n <= 0:
        return [0.0, 1.0]
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return [max(0.0, centre - half), min(1.0, centre + half)]


def estimate_rate(rows, outcomes, stratified=False):
    """Weighted/stratified binary rate with CI. Rows are iid within strata."""
    pairs = [(r, float(o)) for r, o in zip(rows, outcomes)]
    if not stratified:
        n = len(pairs)
        p = sum(o for _, o in pairs) / n if n else 0.0
        lo, hi = wilson(p, n)
        return {"n": n, "estimate": p, "ci_low": lo, "ci_high": hi,
                "method": "wilson_iid"}
    by = {}
    for r, o in pairs:
        by.setdefault(r["stratum"], []).append((r.get("stratum_mass", 0.0), o))
    est, var, detail = 0.0, 0.0, {}
    for k, items in by.items():
        mass = items[0][0]
        n = len(items)
        p = sum(o for _, o in items) / n
        est += mass * p
        var += mass * mass * p * (1 - p) / max(1, n)
        detail[k] = {"mass": mass, "n": n, "rate": p,
                     "ci": wilson(p, n)}
    se = sqrt(var)
    return {"n": len(pairs), "estimate": est, "se": se,
            "ci_low": max(0.0, est - 1.96 * se),
            "ci_high": min(1.0, est + 1.96 * se),
            "method": "stratified_normal", "strata": detail}
