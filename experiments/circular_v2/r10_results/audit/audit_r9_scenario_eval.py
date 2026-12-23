"""Exact hand-loss mode evaluators (active, random, adversarial)."""
import math
from collections import Counter

from experiments.circular_v2.r9 import probability


def norm_routes(routes):
    return [({int(k): int(v) for k, v in (r.get("hand_min") or {}).items()},
             {int(k): int(v) for k, v in (r.get("deck_min") or {}).items()},
             list(r.get("generic") or ()))
            for r in routes]


def route_ok(rt, h, rem):
    hmin, dmin, gen = rt
    for c, n in hmin.items():
        if h.get(c, 0) < n:
            return False
    for c, n in dmin.items():
        if rem.get(c, 0) < n:
            return False
    if gen:
        avail = {c: n - hmin.get(c, 0) for c, n in h.items()
                 if n - hmin.get(c, 0) > 0}
        if not probability._match_generic(gen, avail):
            return False
    return True


def any_ok(routes_norm, h, rem):
    return any(route_ok(rt, h, rem) for rt in routes_norm)


def discard_outcomes(hand, k):
    items = tuple(sorted((int(c), int(n)) for c, n in hand.items() if int(n) > 0))
    out = []

    def rec(i, left, acc, ways):
        if i == len(items):
            if left == 0:
                out.append((tuple(sorted(acc)), ways))
            return
        c, n = items[i]
        for d in range(min(n, left) + 1):
            if d:
                acc.append((c, d))
            rec(i + 1, left - d, acc, ways * math.comb(n, d))
            if d:
                acc.pop()

    rec(0, int(k), [], 1)
    return out


def subhand(hand, discarded):
    h = Counter(hand)
    for c, n in discarded:
        h[c] -= n
        if h[c] == 0:
            del h[c]
    return h


def hand_loss_modes(hand, routes_norm, rem, k):
    """Return (active_bool, random_fav, random_total, adversarial_bool)."""
    outs = discard_outcomes(hand, k)
    flags = []
    for discarded, ways in outs:
        sub = subhand(hand, discarded)
        flags.append((any_ok(routes_norm, sub, rem), ways))
    active = 1 if any(ok for ok, _ in flags) else 0
    random_fav = sum(ways for ok, ways in flags if ok)
    random_total = math.comb(sum(hand.values()), k)
    adversarial = 1 if all(ok for ok, _ in flags) else 0
    return active, random_fav, random_total, adversarial
