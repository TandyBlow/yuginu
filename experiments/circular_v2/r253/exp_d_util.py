"""Shared helpers and constants for Experiment D."""
from . import deck as D
from . import tactic as T

GOAL = {"target": D.TARGET, "goal_level": "G3",
        "granted_by": D.GRANT, "material_card": D.GRANT}
KS = (1, 2, 3, 4)
BUDGETS = {1: 30000, 2: 80000, 3: 150000, 4: 250000}
CAPS = {1: 50, 2: 500, 3: 2000, 4: 4000}


def cfg(row):
    return [row[f"x{i}"] for i in range(5)] + [row["s_eq"], row["s_m"]]


def deck_from_cfg(c):
    xd = {c0: c[i] for i, c0 in enumerate(D.CANDIDATES_5)}
    sup = {D.EQUATION: c[5], D.MAGE: c[6]}
    return D.build_deck(xd, sup)


def best_le(rows, B):
    cand = [r for r in rows if r["slots"] <= B]
    mx = max(r["numerator"] for r in cand)
    ties = [r for r in cand if r["numerator"] == mx]
    return min(ties, key=lambda r: (r["slots"], cfg(r)))


def overlap(a, b):
    ka = {T.condition_key(t) for t in a["tactics"]}
    kb = {T.condition_key(t) for t in b["tactics"]}
    return {"a": len(ka), "b": len(kb), "shared": len(ka & kb)}
