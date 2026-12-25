"""Shared grid-row helpers for Experiment E."""
from . import deck as D


def cfg_of(r, nx):
    return tuple(int(r[f"x{i}"]) for i in range(nx)) + (
        int(r["s_eq"]), int(r["s_m"]))


def best_le(rows, B, filt=None, nx=5):
    cand = [r for r in rows if int(r["slots"]) <= B and
            (filt is None or filt(r))]
    if not cand:
        return None
    mx = max(int(r["numerator"]) for r in cand)
    ties = [r for r in cand if int(r["numerator"]) == mx]
    rep = min(ties, key=lambda r: (int(r["slots"]), cfg_of(r, nx)))
    return {"cfg": list(cfg_of(rep, nx)), "slots": int(rep["slots"]),
            "numerator": mx, "denominator": int(rep["denominator"]),
            "probability": mx / int(rep["denominator"]),
            "tie_count": len(ties),
            "cards": D.spec_text(
                {c: rep[f"x{i}"] for i, c in enumerate(D.CANDIDATES_5)},
                {D.EQUATION: rep["s_eq"], D.MAGE: rep["s_m"]})}
