"""Multiset opening representations and exact multivariate hypergeometric weights."""
from collections import Counter
from itertools import combinations
from math import comb


def hand_multiset(hand):
    return tuple(sorted(hand))


def deck_multiset(deck):
    return Counter(deck)


def opening_multisets(deck, hand_size=5):
    counts = sorted(Counter(deck).items())
    total_cards = sum(n for _, n in counts)
    if hand_size > total_cards:
        return

    def rec(i, remaining, chosen, weight):
        if remaining == 0:
            yield tuple(chosen), weight
            return
        if i >= len(counts):
            return
        code, n = counts[i]
        for k in range(min(n, remaining) + 1):
            chosen.extend([code] * k)
            yield from rec(i + 1, remaining - k, chosen, weight * comb(n, k))
            if k:
                del chosen[-k:]

    yield from rec(0, hand_size, [], 1)


def opening_weight(deck, hand):
    return _weight(Counter(deck), Counter(hand))


def _weight(deck_counts, hand_counts):
    w = 1
    for code, h in hand_counts.items():
        n = deck_counts.get(code, 0)
        if h > n:
            return 0
        w *= comb(n, h)
    return w


def probability(deck, hand):
    total = sum(Counter(deck).values())
    if total == 0:
        return 0.0
    return opening_weight(deck, hand) / comb(total, len(hand))


def summarize_openings(deck, hand_size=5):
    counts = Counter(deck)
    total_hands = comb(sum(counts.values()), hand_size)
    n = 0
    weight_sum = 0
    for _, weight in opening_multisets(deck, hand_size):
        n += 1
        weight_sum += weight
    return {
        "deck_size": sum(counts.values()), "distinct_cards": len(counts),
        "hand_size": hand_size, "physical_hands": total_hands,
        "distinct_multisets": n, "weight_sum": weight_sum,
        "normalized_sum": weight_sum / total_hands if total_hands else 0.0,
    }


def brute_force_distribution(deck, hand_size=5):
    out = Counter()
    for idx in combinations(range(len(deck)), hand_size):
        out[hand_multiset(deck[i] for i in idx)] += 1
    total = comb(len(deck), hand_size)
    return {hand: count / total for hand, count in out.items()}
