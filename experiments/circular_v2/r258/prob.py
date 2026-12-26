"""Exact 5-card hand probabilities reusing R25.3 multiset enumeration."""
from collections import Counter
from math import comb

from experiments.circular_v2.r253 import prob as R253


def exact_event(deck_counts, class_of, predicate, hand_size=5):
    """Exact integer numerator/denominator over multiset classes."""
    counts = Counter()
    for cid, n in deck_counts.items():
        if int(n) > 0:
            counts[class_of(int(cid))] += int(n)
    keys = sorted(counts, key=str)
    classes = [{"count": counts[k]} for k in keys]
    total = comb(sum(counts.values()), hand_size)
    fav = 0
    for h, w in R253.enumerate_hands(classes, hand_size):
        pred_counts = {keys[i]: h[i] for i in range(len(keys))}
        if predicate(pred_counts):
            fav += w
    return {"numerator": fav, "denominator": total,
            "probability": fav / total if total else 0.0}


def p_at_least(deck_counts, cids, k=1, hand_size=5):
    want = {int(c) for c in cids}
    return exact_event(
        deck_counts, lambda cid: 1 if cid in want else 0,
        lambda counts: counts.get(1, 0) >= int(k), hand_size)


def p_card_at_least(deck_counts, cid, k=1, hand_size=5):
    return p_at_least(deck_counts, [int(cid)], k, hand_size)


def hand_has_any(deck_counts, cids, hand_size=5):
    return p_at_least(deck_counts, cids, 1, hand_size)


def p_two_distinct_names(deck_counts, cids, hand_size=5):
    total = sum(int(v) for v in deck_counts.values() if int(v) > 0)
    cids = [int(c) for c in cids if int(deck_counts.get(int(c), 0)) > 0]
    denom = comb(total, hand_size)

    def c0(n, k):
        return comb(n, k) if n >= k >= 0 else 0
    H = sum(int(deck_counts[c]) for c in cids)
    at_least2 = (denom - c0(total - H, hand_size) -
                 H * c0(total - H, hand_size - 1))
    same = 0
    for c in cids:
        n = int(deck_counts[c])
        for j in range(2, min(n, hand_size) + 1):
            same += c0(n, j) * c0(total - H, hand_size - j)
    num = at_least2 - same
    return {"numerator": num, "denominator": denom,
            "probability": num / denom if denom else 0.0}


def duplicate_tradeoff(deck_counts, cid, hand_size=5):
    p1 = p_card_at_least(deck_counts, cid, 1, hand_size)
    p2 = p_card_at_least(deck_counts, cid, 2, hand_size)
    p3 = p_card_at_least(deck_counts, cid, 3, hand_size)
    return {"hold_ge1": p1, "hold_ge2": p2, "hold_ge3": p3,
            "hold_ge2_given_ge1": (p2["probability"] / p1["probability"]
                                   if p1["probability"] else None),
            "marginal_second": p2["probability"] - p1["probability"]}


def p_have_table(deck_counts, cids, hand_size=5):
    out = {}
    for cid in cids:
        cid = int(cid)
        n = int(deck_counts.get(cid, 0))
        if n <= 0:
            out[str(cid)] = {"count_in_deck": 0, "hold_ge1": {
                "numerator": 0, "denominator": comb(sum(deck_counts.values()),
                                                    hand_size),
                "probability": 0.0},
                "hold_ge2": {"numerator": 0,
                             "denominator": comb(sum(deck_counts.values()),
                                                 hand_size),
                             "probability": 0.0},
                "marginal_second": 0.0}
            continue
        d = duplicate_tradeoff(deck_counts, cid, hand_size)
        d["count_in_deck"] = n
        out[str(cid)] = d
    return out


def union_items_prob(deck_counts, items, hand_size=5):
    """Exact 5-card hand sweep with per-card conditional trigger rates."""
    counts = Counter({int(k): int(v) for k, v in deck_counts.items()
                      if int(v) > 0})
    total = sum(counts.values())
    denom = comb(total, hand_size)
    items = [(int(c), float(p)) for c, p in items
             if int(c) in counts and p is not None and float(p) > 0]
    if not items:
        return {"probability": 0.0, "denominator": denom,
                "numerator_float": 0.0, "items": []}
    used = sum(counts[c] for c, _ in items)
    classes = [{"count": counts[c]} for c, _ in items]
    if total - used > 0:
        classes.append({"count": total - used})
    num = 0.0
    for h, w in R253.enumerate_hands(classes, hand_size):
        q = 1.0
        for i, (_, p) in enumerate(items):
            if h[i] > 0:
                q *= (1.0 - p)
        num += w * (1.0 - q)
    return {"probability": num / denom if denom else 0.0,
            "denominator": denom, "numerator_float": num,
            "items": [[c, p] for c, p in items]}


def conditional_labeled(p_have_prob, legal_rate, resolve_rate, impact_rate):
    """Separate P_have (exact) from sampled conditional rates."""
    return {
        "P_have_exact": p_have_prob,
        "P_legal_sampled": (None if legal_rate is None or
                            p_have_prob is None
                            else p_have_prob * legal_rate),
        "P_resolve_sampled": (None if resolve_rate is None or
                              p_have_prob is None else
                              p_have_prob * legal_rate * resolve_rate),
        "P_impact_sampled": (None if impact_rate is None or
                             p_have_prob is None else
                             p_have_prob * legal_rate * impact_rate),
        "note": "P_have exact integer; P_legal/P_resolve/P_impact use "
                "real-engine sampled conditional rates, not exact.",
    }
