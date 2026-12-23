"""Explicit interruption-resilience scenarios (no opponent probability)."""
import math
from collections import Counter
from itertools import combinations

from . import probability

DENOM = math.comb(40, 5)


def _route_ok(route, hand, remaining):
    """route_feasible against explicit hand + remaining deck (not full 40)."""
    fake_deck = Counter(remaining) + Counter(hand)
    return probability.route_feasible(route, hand, fake_deck)


def _any_route(routes, hand, remaining):
    return any(_route_ok(r, hand, remaining) for r in routes)


def _hand_items(hand):
    return [(c, n) for c, n in sorted(hand.items()) if n > 0]


def _subhands(hand, remove):
    items = _hand_items(hand)
    out = set()
    for picks in combinations(
            [c for c, n in items for _ in range(n)], remove):
        h = Counter(hand)
        for c in picks:
            h[c] -= 1
            if h[c] == 0:
                del h[c]
        out.add(tuple(sorted(h.items())))
    return [Counter(dict(x)) for x in out]


def evaluate(deck_counts, routes, starters=()):
    deck = Counter({int(k): int(v) for k, v in dict(deck_counts).items()
                    if int(v) > 0})
    states = list(probability.enumerate_hand_states(deck, sorted(deck)))
    n_states = len(states)
    base = lost1 = lost2 = 0
    stripped = {int(c): 0 for c in starters}
    stripped_cond = {int(c): 0 for c in starters}
    for hand, w in states:
        remaining = Counter(deck)
        remaining.subtract(hand)
        if _any_route(routes, hand, remaining):
            base += w
        if any(_any_route(routes, sub, remaining)
               for sub in _subhands(hand, 1)):
            lost1 += w
        if any(_any_route(routes, sub, remaining)
               for sub in _subhands(hand, 2)):
            lost2 += w
        for c in stripped:
            if hand.get(c, 0) <= 0:
                continue
            h = Counter(hand)
            h[c] -= 1
            if h[c] == 0:
                del h[c]
            # stripped card goes to grave, not back to deck.
            if _any_route(routes, h, remaining):
                stripped_cond[c] += w
            stripped[c] += w
    return {
        "hand_states": n_states,
        "scenarios": {
            "s0_normal_opening": {
                "description": "5-card opening, no interruption",
                "numerators": base, "denominator": DENOM,
                "prob": round(base / DENOM, 8),
                "percent": round(100.0 * base / DENOM, 6)},
            "s1_one_random_card_lost": {
                "description": "discard one random hand card before play; replan",
                "numerators": lost1, "denominator": DENOM,
                "prob": round(lost1 / DENOM, 8),
                "percent": round(100.0 * lost1 / DENOM, 6)},
            "s2_two_random_cards_lost": {
                "description": "discard two random hand cards before play; replan",
                "numerators": lost2, "denominator": DENOM,
                "prob": round(lost2 / DENOM, 8),
                "percent": round(100.0 * lost2 / DENOM, 6)},
            "s3_named_starter_stripped": {
                "description": "remove one copy of named starter from hand; replan",
                "by_card": {
                    str(c): {
                        "hands_containing_card_prob":
                            round(stripped[c] / DENOM, 8),
                        "covered_after_strip_prob":
                            round(stripped_cond[c] / DENOM, 8),
                        "conditional_coverage_after_strip":
                            round(stripped_cond[c] / max(1, stripped[c]), 8),
                    } for c in sorted(stripped)},
            },
        },
    }
