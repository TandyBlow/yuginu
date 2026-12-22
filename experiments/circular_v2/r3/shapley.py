"""Exact Shapley and interaction summaries over subset value tables."""
from itertools import combinations
from math import factorial


def shapley(values, players):
    """values: dict[frozenset, float] for every subset of players."""
    n = len(players)
    out = {}
    for p in players:
        total = 0.0
        others = [q for q in players if q != p]
        for k in range(n):
            for subset in combinations(others, k):
                s = frozenset(subset)
                w = factorial(k) * factorial(n - k - 1) / factorial(n)
                total += w * (values.get(s | {p}, 0.0) - values.get(s, 0.0))
        out[p] = total
    return out


def pairwise_interactions(values, players):
    out = {}
    for a, b in combinations(players, 2):
        base = values.get(frozenset(), 0.0)
        va = values.get(frozenset({a}), 0.0) - base
        vb = values.get(frozenset({b}), 0.0) - base
        vab = values.get(frozenset({a, b}), 0.0) - base
        out[f"{a}|{b}"] = {
            "single_a": va, "single_b": vb, "joint": vab,
            "interaction": vab - va - vb,
        }
    return out


def subset_table(values, players):
    rows = []
    for k in range(len(players) + 1):
        for subset in combinations(players, k):
            s = frozenset(subset)
            rows.append({"enabled": sorted(s), "value": values.get(s)})
    return rows
