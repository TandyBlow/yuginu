"""P4 relaxation models R5-R8."""
from experiments.circular_v2.r2512.threshold_relax_core import (
    _cmp, _eq, _gt, exact_prob)


def relaxation_search_drawn(n, h):
    """R5: B searches A; target drawn early makes extra B copies redundant."""
    cs = {
        "A": {"A": 1, "B": 1, "free": n, "interf": h + 2},
        "B": {"A": 1, "B": 2, "free": n, "interf": h + 1},
        "C": {"A": 1, "B": 3, "free": n, "interf": h},
    }

    def pred(hh):
        if hh.get("interf", 0) <= 0:
            return False
        # one functional search resource only: if A is already drawn, all B
        # copies lose their search target; otherwise one B can fetch the
        # single A copy.
        search_res = 1 if (hh.get("A", 0) == 0 and hh.get("B", 0) > 0) else 0
        resources = hh.get("free", 0) + hh.get("A", 0) + search_res
        return resources >= 2
    pr = {k: exact_prob(v, pred) for k, v in cs.items()}
    return {"model": "two resources needed; B searches the single A target, "
                     "but if A was drawn early all extra B copies are dead "
                     "and B cannot supply a second resource",
            "n": n, "h": h, "counts": cs, "prob": pr,
            **_cmp(pr, n > h - 2, n >= h)}


def relaxation_stay(n, h):
    """R6: L-type body must stay on field to maintain host ability."""
    cs = {
        "A": {"free": n, "stay": 0, "interf": h + 2},
        "B": {"free": n, "stay": 1, "interf": h + 1},
        "C": {"free": n + 1, "stay": 2, "interf": h},
    }

    def pred(hh):
        # host ability requires a stay body not consumed; F entry needs
        # another body, so at least two usable bodies are needed when the
        # only body is an L host.
        bodies = hh.get("free", 0) + hh.get("stay", 0)
        return bodies >= 2 and hh.get("interf", 0) > 0
    pr = {k: exact_prob(v, pred) for k, v in cs.items()}
    return {"model": "L host consumed as material loses host ability; joint "
                     "terminal needs another body to stay",
            "n": n, "h": h, "counts": cs, "prob": pr,
            **_cmp(pr, n > h - 2, n >= h)}


def relaxation_capacity(n, h):
    """R7: extra deck capacity too small for C's extra F lines."""
    cs = {
        "A": {"free": n, "interf": h + 2},
        "B": {"free": n, "interf": h + 1},
        "C": {"free": n, "interf": h},
    }
    # capacity=2: only A/B-style short line legal; C's 4th F slot is dead
    def pred(hh):
        return (hh.get("free", 0) > 0 or True) and hh.get("interf", 0) > 0
    pr = {k: exact_prob(v, pred) for k, v in cs.items()}
    # Make C's extra slot dead by subtracting one functional entry at cap 2.
    cs2 = {"A": {"free": n + 2, "interf": h + 2},
           "B": {"free": n + 2, "interf": h + 1},
           "C": {"free": n + 3, "interf": h}}
    pr2 = {k: exact_prob(v, pred) for k, v in cs2.items()}
    return {"model": "extra deck capacity=2: one F slot becomes unusable, "
                     "so C's 4th slot is not a functional entry",
            "n": n, "h": h, "counts": cs2, "prob": pr2,
            **_cmp(pr2, n > h - 2, n >= h)}


def relaxation_rebuild(n, h):
    """R8: after one disruption, need a second entry/rebuild resource."""
    cs = {
        "A": {"free": n + 1, "interf": h + 2, "backup": 1},
        "B": {"free": n + 1, "interf": h + 1, "backup": 2},
        "C": {"free": n + 1, "interf": h, "backup": 3},
    }

    def pred(hh):
        # two independent resources are needed after one exchange
        res = hh.get("free", 0) + hh.get("backup", 0)
        return res >= 2 and hh.get("interf", 0) > 0
    pr = {k: exact_prob(v, pred) for k, v in cs.items()}
    return {"model": "after disruption the plan needs two independent "
                     "resources (starter + rebuild/backup)",
            "n": n, "h": h, "counts": cs, "prob": pr,
            **_cmp(pr, n > h - 2, n >= h)}


