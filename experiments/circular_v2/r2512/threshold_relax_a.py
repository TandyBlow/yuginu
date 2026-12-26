"""P4 relaxation models R1-R4."""
from experiments.circular_v2.r2512.threshold_relax_core import (
    _cmp, _eq, _gt, exact_prob)


def relaxation_unequal(n, h):
    """R1: F slots include redundant search names (not independent entries)."""
    cs = {
        "A": {"free": n + 1, "dead": 1, "interf": h + 2},
        "B": {"free": n + 1, "dead": 2, "interf": h + 1},
        "C": {"free": n + 2, "dead": 2, "interf": h},
    }
    pr = {k: exact_prob(v, lambda hh: hh.get("free", 0) > 0 and
                        hh.get("interf", 0) > 0) for k, v in cs.items()}
    return {"model": "F search names collapse to one functional entry "
                     "(A+B still one starter); C gains only +1 functional entry",
            "n": n, "h": h, "counts": cs,
            "prob": pr, **_cmp(pr, n > h - 2, n >= h)}


def relaxation_normal(n, h):
    """R2: some entries and interference use the single normal summon."""
    cs = {
        "A": {"free": n, "normal_entry": 1, "normal_interf": 1,
              "interf": h + 2},
        "B": {"free": n, "normal_entry": 2, "normal_interf": 1,
              "interf": h + 1},
        "C": {"free": n, "normal_entry": 3, "normal_interf": 1,
              "interf": h},
    }

    def pred(hh):
        e = hh.get("free", 0) + hh.get("normal_entry", 0)
        i = hh.get("interf", 0) + hh.get("normal_interf", 0)
        normals = hh.get("normal_entry", 0) + hh.get("normal_interf", 0)
        if e <= 0 or i <= 0:
            return False
        # both a normal entry and normal interference need the same normal
        if hh.get("normal_entry", 0) > 0 and hh.get("normal_interf", 0) > 0 \
                and hh.get("free", 0) == 0 and hh.get("interf", 0) == 0:
            return False
        return normals <= 1 or (hh.get("free", 0) > 0 and
                                hh.get("interf", 0) > 0)
    pr = {k: exact_prob(v, pred) for k, v in cs.items()}
    return {"model": "one normal summon shared by normal-only entries and "
                     "normal-only interference; both need distinct normal or "
                     "a free alternative",
            "n": n, "h": h, "counts": cs, "prob": pr,
            **_cmp(pr, n > h - 2, n >= h)}


def relaxation_overlap(n, h):
    """R3: some interference cards are also starters (same entity)."""
    cs = {
        "A": {"free": n, "both": 1, "interf": h + 1},
        "B": {"free": n, "both": 1, "interf": h + 1},
        "C": {"free": n + 1, "both": 1, "interf": h},
    }

    def pred(hh):
        return (hh.get("free", 0) + hh.get("both", 0) > 0 and
                hh.get("interf", 0) + hh.get("both", 0) > 0)
    pr = {k: exact_prob(v, pred) for k, v in cs.items()}
    return {"model": "one card counts simultaneously as entry and "
                     "interference (two-axis overlap)",
            "n": n, "h": h, "counts": cs, "prob": pr,
            **_cmp(pr, n > h - 2, n >= h)}


def relaxation_two_starter(n, h):
    """R4: terminal needs two distinct starter groups (e.g., same-name lock)."""
    cs = {
        "A": {"free": n, "grp2": 1, "interf": h + 2},
        "B": {"free": n, "grp2": 2, "interf": h + 1},
        "C": {"free": n, "grp2": 3, "interf": h},
    }
    pr = {k: exact_prob(v, lambda hh: hh.get("free", 0) > 0 and
                        hh.get("grp2", 0) > 0)
          for k, v in cs.items()}
    return {"model": "two-card starter requirement / same-name conflict: "
                     "need host group and second group",
            "n": n, "h": h, "counts": cs, "prob": pr,
            **_cmp(pr, n > h - 2, n >= h)}


