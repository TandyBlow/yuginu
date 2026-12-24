"""Exact paired statistics used by R22 and R21 audits."""
import math


def mcnemar_exact_two_sided(a_only, b_only):
    """Exact two-sided McNemar from discordant counts (a_only, b_only)."""
    a, b = int(a_only), int(b_only)
    n = a + b
    if n <= 0:
        return 1.0
    k = min(a, b)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / (2 ** n)
    return min(1.0, 2.0 * tail)


def mcnemar_from_sets(wins_a, wins_b):
    """Return discordant counts and exact two-sided p for paired seed sets."""
    sa, sb = set(wins_a), set(wins_b)
    a_only, b_only = len(sa - sb), len(sb - sa)
    both = len(sa & sb)
    return {
        "a_wins": len(sa), "b_wins": len(sb), "both": both,
        "a_only": a_only, "b_only": b_only,
        "mcnemar_exact_p": mcnemar_exact_two_sided(a_only, b_only),
    }


def holm_adjust(pvals):
    """Holm-Bonferroni adjusted p-values for a list of (key, p) pairs."""
    items = sorted(pvals, key=lambda kv: kv[1])
    m = len(items)
    out, running = {}, 0.0
    for i, (key, p) in enumerate(items):
        adj = min(1.0, max(running, (m - i) * float(p)))
        running = adj
        out[key] = adj
    return out
