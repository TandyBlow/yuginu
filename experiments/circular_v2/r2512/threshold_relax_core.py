"""P4 relaxation helpers / counterexample models (split for <=200 lines)."""
from math import comb

from experiments.circular_v2.r2512 import paths as P

N = 40
K = 5
EPS = 1e-12


def _gt(a, b):
    return a > b + EPS


def _eq(a, b):
    return abs(a - b) <= EPS


def _hand_enum(counts):
    """Exact 5-card draw weights for category counts {name: count}."""
    items = [(k, int(v)) for k, v in counts.items() if int(v) > 0]
    used = sum(v for _, v in items)
    if used > N:
        return
    items.append(("Z", N - used))
    total = comb(N, K)
    cur = {}

    def rec(pos, left, ways):
        if pos == len(items):
            if left == 0:
                yield dict(cur), ways / total
            return
        k, c = items[pos]
        for x in range(min(c, left) + 1):
            cur[k] = x
            yield from rec(pos + 1, left - x, ways * comb(c, x))
        cur[k] = 0

    yield from rec(0, K, 1)


def exact_prob(counts, pred):
    s = 0.0
    for h, w in _hand_enum(counts):
        if pred(h):
            s += w
    return s


def _scheme_counts(n, h, f_entries, f_kind="free"):
    """A/B/C schemes: total slots n+h+4; caller maps extra slots."""
    return {
        "A": {"free": n, "interf": h, f_kind: 2, "interf": h + 2},
        "B": {"free": n, "interf": h, f_kind: 3, "interf": h + 1},
        "C": {"free": n, "interf": h, f_kind: 4, "interf": h},
    }


def _base_pred(h, need_free=True):
    return (h.get("free", 0) > 0) and (h.get("interf", 0) > 0)


def _cmp(p, basic_a_c, basic_abc):
    gtac = _gt(p["A"], p["C"])
    gtabc = _gt(p["A"], p["B"]) and _gt(p["A"], p["C"])
    return {"A": p["A"], "B": p["B"], "C": p["C"],
            "A_gt_C": gtac, "A_gt_BC": gtabc,
            "ties": [x for x, ok in (("A=C", _eq(p["A"], p["C"])),
                                      ("A=B", _eq(p["A"], p["B"])),
                                      ("B=C", _eq(p["B"], p["C"]))) if ok],
            "basic_cond_AC": basic_a_c, "basic_cond_ABC": basic_abc,
            "flips_AC": gtac != basic_a_c,
            "flips_ABC": gtabc != basic_abc}


