"""P4 exact threshold checks and counterexamples under relaxed assumptions."""
from math import comb
from experiments.circular_v2.r2512 import paths as P

N = 40
K = 5
EPS = 1e-12


def _gt(a, b):
    return a > b + EPS


def _eq(a, b):
    return abs(a - b) <= EPS


def p_ei(e, i):
    if e < 0 or i < 0 or e + i > N:
        return None
    tot = comb(N, K)
    return (1.0 - comb(N - e, K) / tot - comb(N - i, K) / tot +
            comb(N - e - i, K) / tot)


def basic_check():
    rows, a_gt_c, a_gt_bc, ties = [], [], [], []
    for n in range(0, 21):
        for h in range(0, 21):
            if n + h + 4 > N:
                continue
            pa = p_ei(n + 2, h + 2)
            pb = p_ei(n + 3, h + 1)
            pc = p_ei(n + 4, h)
            cond_ac = n > h - 2
            cond_abc = n >= h
            ok_ac = _gt(pa, pc) == cond_ac
            ok_abc = (_gt(pa, pb) and _gt(pa, pc)) == cond_abc
            ties_here = []
            if _eq(pa, pc):
                ties_here.append("A=C")
            if _eq(pa, pb):
                ties_here.append("A=B")
            if _eq(pb, pc):
                ties_here.append("B=C")
            row = {"n": n, "h": h, "A": pa, "B": pb, "C": pc,
                   "A_gt_C": _gt(pa, pc),
                   "A_gt_BC": _gt(pa, pb) and _gt(pa, pc),
                   "cond_AC": cond_ac, "cond_ABC": cond_abc,
                   "ties": ties_here}
            if n in (0, 1, 2, 3, 4, 5, 8, 12) and h in (
                    0, 1, 2, 3, 4, 5, 8, 12):
                rows.append(row)
            if not ok_ac:
                a_gt_c.append(row)
            if not ok_abc:
                a_gt_bc.append(row)
            if ties_here and n in (0, 1, 2, 4, 8) and h in (0, 1, 2, 4, 8):
                ties.append(row)
    return {"rows": rows, "ac_mismatches": a_gt_c,
            "abc_mismatches": a_gt_bc, "ties": ties,
            "ac_checked": sum(1 for n in range(21) for h in range(21)
                              if n + h + 4 <= N),
            "ac_mismatch_count": len(a_gt_c),
            "abc_mismatch_count": len(a_gt_bc)}


def run():
    from experiments.circular_v2.r2512.threshold_relax import run_relaxations
    P.utf8_stdio()
    P.ensure()
    doc = {"basic": basic_check(), "relaxations": run_relaxations()}
    P.write_json("threshold.json", doc)
    return doc


if __name__ == "__main__":
    run()
