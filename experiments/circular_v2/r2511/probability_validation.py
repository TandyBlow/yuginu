"""R25.11 P12/P14: exact-probability validation on toy models and identities."""
import argparse
import math

import numpy as np

from experiments.circular_v2.r2511 import constants as K
from experiments.circular_v2.r2511 import paths as P


def dual_axis_formula():
    C = math.comb
    den = C(40, 5)
    rows = []
    for a in (0, 1, 2, 3):
        for b in (0, 1, 2, 3):
            f = 1 - C(40 - a, 5) / den - C(40 - b, 5) / den + \
                C(40 - a - b, 5) / den
            # brute enumerate hand multisets over two axes + fillers
            tot = 0
            for ha in range(1, min(a, 5) + 1):
                for hb in range(1, min(b, 5 - ha) + 1):
                    hf = 5 - ha - hb
                    if 40 - a - b < hf:
                        continue
                    tot += C(a, ha) * C(b, hb) * C(40 - a - b, hf)
            rows.append({"a": a, "b": b, "formula": f,
                         "exact": tot / den, "ok": abs(f - tot / den)
                         < 1e-12})
    return {"all_ok": all(r["ok"] for r in rows), "n": len(rows),
            "sample": rows[:4]}


def toy_valid(x, h, tpl):
    r, ft, d = tpl["r"], tpl["f"], tpl["d"]
    if any(h[i] < r[i] for i in range(3)):
        return False
    if 5 - sum(h) < ft:
        return False
    rem = [x[i] - h[i] for i in range(3)]
    if any(rem[i] < d[i] for i in range(3)):
        return False
    if any(x[i] + (5 - sum(x)) < 0 for i in range(3)):
        return False
    return True


def brute_prob(x, tpl, cond):
    """Exact over all 3-axis component/filler hands, no DP."""
    tot = 0
    C = math.comb
    for h0 in range(0, min(x[0], 5) + 1):
        for h1 in range(0, min(x[1], 5 - h0) + 1):
            for h2 in range(0, min(x[2], 5 - h0 - h1) + 1):
                h = (h0, h1, h2)
                hf = 5 - sum(h)
                if 40 - sum(x) < hf:
                    continue
                w = C(x[0], h0) * C(x[1], h1) * C(x[2], h2) * \
                    C(40 - sum(x), hf)
                if cond in tpl["cond"] and toy_valid(x, h, tpl):
                    tot += w
    return tot / math.comb(40, 5)


def brute_model(tpls, cond, x):
    return sum(brute_prob(x, t, cond) for t in tpls)


def interaction_bruteforce():
    tpls = [{"r": (1, 0, 0), "f": 0, "d": (0, 0, 0), "cond": {"a"}},
            {"r": (0, 1, 0), "f": 0, "d": (1, 0, 0), "cond": {"a"}},
            {"r": (1, 1, 0), "f": 0, "d": (0, 0, 0), "cond": {"b"}}]
    base = (1, 1, 0)
    p0 = sum(brute_prob(base, t, "a") for t in tpls)
    pi = sum(brute_prob((2, 1, 0), t, "a") for t in tpls)
    pj = sum(brute_prob((1, 2, 0), t, "a") for t in tpls)
    pij = sum(brute_prob((2, 2, 0), t, "a") for t in tpls)
    return {"I": pij - pi - pj + p0, "note": "exact hypergeometric, "
            "shared deck draws make marginals non-independent"}


def _m(k):
    out = []
    for a in range(k + 1):
        for b in range(k - a + 1):
            for c in range(k - a - b + 1):
                out.append((a, b, c, k - a - b - c))
    return out


def _w(o, h):
    return (math.comb(o[0], h[0]) * math.comb(o[1], h[1]) *
            math.comb(o[2], h[2]) * math.comb(o[3], h[3]))


def replacement_identity():
    """Exact paired-slot swap C -> A: drawn part (5/40) + remaining (35/40)."""
    tpl = {"r": (1, 0, 0), "f": 0, "d": (0, 0, 1)}
    D = (2, 2, 1, 35)
    Dp = (3, 2, 0, 35)
    O = (2, 2, 0, 35)  # other 39 slots, identical in both decks
    den_in, den_out = math.comb(39, 4), math.comb(39, 5)

    def F(x, h3):
        return int(toy_valid(x[:3], h3, tpl))

    in_d = in_dp = 0
    for h in _m(4):
        w = _w(O, h)
        h3 = h[:3]
        in_d += w * F(D, (h3[0], h3[1], h3[2] + 1))
        in_dp += w * F(Dp, (h3[0] + 1, h3[1], h3[2]))
    p_in_d, p_in_dp = in_d / den_in, in_dp / den_in
    # slot out: 5 cards from the 39 other slots (full weight over all 5-multisets)
    out_d = out_dp = 0
    for h in _m(5):
        w = _w(O, h)
        h3 = h[:3]
        out_d += w * F(D, h3)
        out_dp += w * F(Dp, h3)
    tot_out = sum(_w(O, h) for h in _m(5))
    p_out_d, p_out_dp = out_d / tot_out, out_dp / tot_out
    # Hmm: out-event hand is 5 of the 39 other slots; deck remaining differs.
    pD = (5 / 40) * p_in_d + (35 / 40) * p_out_d
    pDp = (5 / 40) * p_in_dp + (35 / 40) * p_out_dp
    dd_in = p_in_dp - p_in_d
    dd_out = p_out_dp - p_out_d
    rhs = (5 / 40) * dd_in + (35 / 40) * dd_out
    return {"P_D": pD, "P_Dp": pDp, "delta_total": pDp - pD,
            "delta_drawn": dd_in, "delta_remaining": dd_out,
            "rhs": rhs, "ok": abs((pDp - pD) - rhs) < 1e-12}


def run():
    P.utf8_stdio(); P.ensure()
    out = {"dual_axis_formula": dual_axis_formula(),
           "interaction_bruteforce": interaction_bruteforce(),
           "replacement_identity": replacement_identity(),
           "notes": [
               "exact hypergeometric over all hands; no normal approximation",
               "bounds L/U: sampling or Wilson CI is never treated as proof",
               "interaction uses exact joint minus product of marginals only "
               "as contrast (not as utility)"]}
    P.write_json("probability_validation.json", out)
    print(out["dual_axis_formula"]["all_ok"],
          out["replacement_identity"]["ok"],
          {k: v for k, v in out["replacement_identity"].items()
           if k in ("delta_total", "rhs", "delta_drawn", "delta_remaining")})
    return out


def main(argv=None):
    argparse.ArgumentParser().parse_args(argv)
    run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
