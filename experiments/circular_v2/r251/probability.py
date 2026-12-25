"""Exact 5-card hand probabilities and small-pool exhaustive checks."""
from itertools import combinations
from math import comb

LABELS = ("abstract_coverage_probability", "proven_sufficient_lower_bound",
          "real_engine_sampled_rate", "solver_found_rate", "undecided_rate")


def _relevant(deck_comp):
    return {int(k): int(v) for k, v in deck_comp.items() if int(v) > 0}


def condition_probability(deck_comp, cond, hand_size=5):
    """Exact probability that a hand satisfies cond(counts)->bool.

    deck_comp must be the full deck composition (all cards, including filler).
    """
    rel = _relevant(deck_comp)
    total = sum(rel.values())
    if total < hand_size:
        raise ValueError("deck smaller than hand")
    # relevant cards = those whose count is referenced by cond; we enumerate
    # all cards with positive count (caller keeps deck small or compresses
    # filler into one key that cond ignores).
    cids = sorted(rel)
    denom = comb(total, hand_size)
    acc_prob = 0.0
    acc_ways = 0

    def rec(i, left, counts, ways):
        nonlocal acc_prob, acc_ways
        if i == len(cids):
            if left == 0 and cond(counts):
                acc_prob += ways / denom
                acc_ways += ways
            return
        cid = cids[i]
        for h in range(0, min(rel[cid], left) + 1):
            if h:
                counts[cid] = h
            rec(i + 1, left - h, counts, ways * comb(rel[cid], h))
            counts.pop(cid, None)

    rec(0, hand_size, {}, 1)
    return {"probability": acc_prob, "favorable_hands": acc_ways,
            "total_hands": denom}


def named_groups_probability(deck_comp, groups, hand_size=5):
    """groups: list of (set_of_cids, min_count)."""
    def cond(counts):
        for cids, mn in groups:
            if sum(counts.get(c, 0) for c in cids) < mn:
                return False
        return True
    return condition_probability(deck_comp, cond, hand_size)


def exhaustive_probability(deck_comp, cond, hand_size=5):
    cards = []
    for cid, n in _relevant(deck_comp).items():
        cards.extend([cid] * n)
    total = comb(len(cards), hand_size)
    fav = 0
    for hand in combinations(cards, hand_size):
        counts = {}
        for c in hand:
            counts[c] = counts.get(c, 0) + 1
        if cond(counts):
            fav += 1
    return {"probability": fav / total, "favorable_hands": fav,
            "total_hands": total}


def coverage_labels(abstract_prob=None, lower_bound=None, sampled=None,
                    solver_rate=None, undecided=None):
    vals = (abstract_prob, lower_bound, sampled, solver_rate, undecided)
    return {k: v for k, v in zip(LABELS, vals)}
