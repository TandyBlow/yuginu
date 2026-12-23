"""Exact opening-hand probability for tactic constraints (integer counts)."""
import math
from collections import Counter, defaultdict

DENOM = math.comb(40, 5)


def _denom(d):
    return math.comb(sum(d.values()), 5)


def _norm_deck(deck_counts):
    d = Counter({int(k): int(v) for k, v in dict(deck_counts).items()
                 if int(v) > 0})
    if sum(d.values()) < 5:
        raise ValueError(f"deck must have at least 5 cards, got {sum(d.values())}")
    return d


def route_hand_min(route):
    return {int(k): int(v) for k, v in (route.get("hand_min") or {}).items()
            if int(v) > 0}


def route_deck_min(route):
    return {int(k): int(v) for k, v in (route.get("deck_min") or {}).items()
            if int(v) > 0}


def route_generic(route):
    return list(route.get("generic") or ())


def _match_generic(conds, avail):
    if not conds:
        return True
    conds = sorted(conds, key=lambda c: len(c.get("eligible", ())))
    caps = dict(avail)

    def rec(i):
        if i == len(conds):
            return True
        for code in conds[i].get("eligible", ()):
            if caps.get(code, 0) > 0:
                caps[code] -= 1
                if rec(i + 1):
                    return True
                caps[code] += 1
        return False

    return rec(0)


def route_feasible(route, hand, deck):
    h = Counter({int(k): int(v) for k, v in hand.items()})
    d = Counter({int(k): int(v) for k, v in deck.items()})
    hmin = route_hand_min(route)
    dmin = route_deck_min(route)
    if any(h.get(c, 0) < n for c, n in hmin.items()):
        return False
    for c, n in dmin.items():
        if d.get(c, 0) - h.get(c, 0) < n:
            return False
    generic = route_generic(route)
    if generic:
        avail = Counter()
        for c, n in h.items():
            left = int(n) - int(hmin.get(c, 0))
            if left > 0:
                avail[c] = left
        if not _match_generic(generic, avail):
            return False
    return True


def enumerate_hand_states(deck_counts, codes=None):
    d = _norm_deck(deck_counts)
    codes = sorted(set(int(c) for c in codes if d.get(int(c), 0) > 0)) \
        if codes is not None else sorted(d)
    rest = [c for c in sorted(d) if c not in set(codes)]
    rest_total = sum(d[c] for c in rest)

    def rec(i, left, acc, w):
        if i == len(codes):
            if left <= rest_total:
                yield dict(acc), w * math.comb(rest_total, left)
            return
        c = codes[i]
        for h in range(min(d[c], left) + 1):
            if h:
                acc[c] = h
            yield from rec(i + 1, left - h, acc, w * math.comb(d[c], h))
            if h:
                del acc[c]

    yield from rec(0, 5, {}, 1)


def coverage_single_gf(route, deck_counts):
    d = _norm_deck(deck_counts)
    hmin = route_hand_min(route)
    dmin = route_deck_min(route)
    for c, n in list(hmin.items()) + list(dmin.items()):
        if n > 0 and c not in d:
            return 0, _denom(d)
    dp = [0] * 6
    dp[0] = 1
    for c, x in sorted(d.items()):
        lo = int(hmin.get(c, 0))
        hi = min(x, 5, x - int(dmin.get(c, 0)))
        if hi < lo:
            return 0, _denom(d)
        ndp = [0] * 6
        for used in range(6):
            if dp[used] == 0:
                continue
            for h in range(lo, min(hi, 5 - used) + 1):
                ndp[used + h] += dp[used] * math.comb(x, h)
        dp = ndp
    return dp[5], _denom(d)


def coverage_union(routes, deck_counts):
    from .probability_union import coverage_union as _cu
    return _cu(routes, deck_counts)


def coverage(routes, deck_counts):
    num, den = coverage_union(routes, deck_counts)
    return {"numerator": int(num), "denominator": int(den),
            "probability": num / den if den else 0.0,
            "percent": round(100.0 * num / den, 6) if den else 0.0}


def brute_force_coverage(routes, deck_counts):
    d = _norm_deck(deck_counts)
    cards = [c for c in sorted(d) for _ in range(d[c])]
    total = 0
    fav = 0
    n = len(cards)
    for a in range(n):
        for b in range(a + 1, n):
            for c in range(b + 1, n):
                for e in range(c + 1, n):
                    for f in range(e + 1, n):
                        h = Counter([cards[a], cards[b], cards[c],
                                     cards[e], cards[f]])
                        total += 1
                        if any(route_feasible(r, h, d) for r in routes):
                            fav += 1
    return fav, total
