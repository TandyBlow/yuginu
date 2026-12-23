"""Hand-loss primitives: feasibility, discard outcomes, exact per-hand models."""
import math
from collections import Counter
from functools import lru_cache

from ..r9 import probability

MODES = ("active", "random", "adversarial")


def _h(route, key):
    return {int(k): int(v) for k, v in (route.get(key) or {}).items()
            if int(v) > 0}


def route_feasible_state(route, hand, remaining_deck, grave=None):
    h = Counter({int(k): int(v) for k, v in dict(hand).items() if int(v) > 0})
    d = Counter({int(k): int(v) for k, v in dict(remaining_deck).items()
                 if int(v) > 0})
    g = Counter({int(k): int(v) for k, v in dict(grave or {}).items()
                 if int(v) > 0})
    hmin, dmin = _h(route, "hand_min"), _h(route, "deck_min")
    gmin = _h(route, "grave_min")
    for c, n in hmin.items():
        if h.get(c, 0) < n:
            return False
    for c, n in dmin.items():
        if d.get(c, 0) < n:
            return False
    for c, n in gmin.items():
        if g.get(c, 0) < n:
            return False
    generic = probability.route_generic(route)
    if generic:
        avail = Counter()
        for c, n in h.items():
            left = int(n) - int(hmin.get(c, 0))
            if left > 0:
                avail[c] = left
        if not probability._match_generic(generic, avail):
            return False
    return True


@lru_cache(maxsize=None)
def _outcomes_cached(items, k):
    out = []

    def rec(i, left, acc, ways):
        if i == len(items):
            if left == 0:
                out.append((tuple(sorted(acc)), ways))
            return
        code, n = items[i]
        for d in range(min(n, left) + 1):
            if d:
                acc.append((code, d))
            rec(i + 1, left - d, acc, ways * math.comb(n, d))
            if d:
                acc.pop()

    rec(0, int(k), [], 1)
    return out


def discard_outcomes(hand, k):
    items = tuple(sorted((int(c), int(n)) for c, n in hand.items()
                         if int(n) > 0))
    total = sum(n for _c, n in items)
    if k < 0 or k > total:
        return [], 0
    return list(_outcomes_cached(items, int(k))), math.comb(total, int(k))


def _subhand(hand, discarded):
    h = Counter(hand)
    for c, n in discarded:
        h[c] -= n
        if h[c] == 0:
            del h[c]
    return h


def _feasible(routes, hand, remaining_deck, grave=None):
    return any(route_feasible_state(r, hand, remaining_deck, grave=grave)
               for r in routes)


def hand_loss(hand, routes, remaining_deck, k, mode, grave_model=True):
    """Return (numerator, denominator) exact success for one hand state."""
    outcomes, total_ways = discard_outcomes(hand, k)
    if k == 0:
        ok = _feasible(routes, hand, remaining_deck)
        return (1 if ok else 0), 1
    flags = []
    for discarded, ways in outcomes:
        sub = _subhand(hand, discarded)
        grave = dict(discarded) if grave_model else None
        flags.append((_feasible(routes, sub, remaining_deck, grave=grave),
                      ways))
    if mode == "active":
        return (1 if any(ok for ok, _w in flags) else 0), 1
    if mode == "adversarial":
        return (1 if all(ok for ok, _w in flags) else 0), 1
    if mode == "random":
        num = sum(ways for ok, ways in flags if ok)
        return num, total_ways
    raise ValueError(f"unknown mode: {mode}")


def _relevant_codes(routes, extras=()):
    codes = set(int(x) for x in extras)
    for r in routes:
        for key in ("hand_min", "deck_min", "grave_min"):
            codes |= set(int(k) for k in (r.get(key) or {}))
        for g in probability.route_generic(r):
            codes |= set(int(x) for x in g.get("eligible", ()))
    return codes


def compile_routes(routes):
    out = []
    for r in routes:
        hmin = tuple(sorted(_h(r, "hand_min").items()))
        dmin = tuple(sorted(_h(r, "deck_min").items()))
        gmin = tuple(sorted(_h(r, "grave_min").items()))
        generic = tuple(frozenset(int(x) for x in g.get("eligible", ()))
                        for g in probability.route_generic(r))
        out.append((hmin, dmin, gmin, generic))
    return tuple(out)


def _ok_one(compiled, hand, remaining, grave):
    hmin, dmin, gmin, generic = compiled
    for c, n in hmin:
        if hand.get(c, 0) < n:
            return False
    for c, n in dmin:
        if remaining.get(c, 0) < n:
            return False
    for c, n in gmin:
        if grave.get(c, 0) < n:
            return False
    if generic:
        avail = {}
        hmin_d = dict(hmin)
        for c, n in hand.items():
            if c < 0:
                continue
            left = int(n) - hmin_d.get(c, 0)
            if left > 0:
                avail[c] = left
        need = sorted(generic, key=len)

        def match(i):
            if i == len(need):
                return True
            for c in need[i]:
                if avail.get(c, 0) > 0:
                    avail[c] -= 1
                    if match(i + 1):
                        avail[c] += 1
                        return True
                    avail[c] += 1
            return False

        if not match(0):
            return False
    return True


def any_ok(compiled, hand, remaining, grave=None):
    grave = grave or {}
    return any(_ok_one(r, hand, remaining, grave) for r in compiled)
