"""P8 directed single-copy replacement paired identity validation."""
import csv
import json

import numpy as np

from experiments.circular_v2.r25112 import constants as K
from experiments.circular_v2.r25112 import handspace as HS
from experiments.circular_v2.r25112 import library as LB
from experiments.circular_v2.r25112 import paths as P

from experiments.circular_v2.r25112.replacement_lib import (
    METRICS, _arr, _prep, _bits, _branch)


def analyze(mode, variant):
    caps_arr, arr_idx, pm = _arr(mode, variant)
    names, cap_idx, hidx = _prep(mode, variant)
    metrics = [m for m in METRICS if m in arr_idx and m in cap_idx]
    mbits = [cap_idx[m] for m in metrics]
    ajs = [arr_idx[m] for m in metrics]
    vecs = [tuple(x) for x in HS.VECTORS]
    vindex = {v: i for i, v in enumerate(vecs)}
    rows = []
    summary_rows = []
    cache = {}
    eff_bit = cap_idx.get("effective_terminal_any")
    hand_eff = []
    for x in vecs:
        arr = [False] * len(HS.HANDS)
        if eff_bit is not None:
            for hi, h in enumerate(HS.HANDS):
                if any(h[k] > x[k] for k in range(K.N)) or                         HS.weight(x, h) <= 0:
                    continue
                b = _bits(hidx, hi, x, h, cap_idx)
                arr[hi] = bool((b >> eff_bit) & 1)
        hand_eff.append(arr)
    vcaps = []
    for xi in range(len(vecs)):
        vcaps.append({m for m in arr_idx
                      if pm[xi, arr_idx[m]] > 1e-12})

    def br(O, deck, forced):
        key = (O, deck, forced)
        if key not in cache:
            cache[key] = _branch(O, deck, forced, hidx, cap_idx, mbits)
        return cache[key]

    max_err = 0.0
    max_law_err = 0.0
    n_edges = 0
    for X in vecs:
        rx = vindex[X]
        for j in range(K.N):
            if X[j] <= 0:
                continue
            O = tuple(X[k] - (1 if k == j else 0) for k in range(K.N))
            in_j = br(O, X, j)
            out_j = br(O, X, None)
            pX_branch = (5.0 / 40.0) * in_j + (35.0 / 40.0) * out_j
            pX_arr = pm[rx, ajs]
            max_law_err = max(max_law_err,
                              float(np.max(np.abs(pX_branch - pX_arr))))
            for i in range(K.N):
                if i == j or X[i] >= K.MAX_COPIES:
                    continue
                Xp = tuple(O[k] + (1 if k == i else 0)
                           for k in range(K.N))
                rxp = vindex[Xp]
                in_i = br(O, Xp, i)
                out_i = br(O, Xp, None)
                pXp_arr = pm[rxp, ajs]
                dtotal = pXp_arr - pX_arr
                ddrawn = in_i - in_j
                drem = out_i - out_j
                rhs = (5.0 / 40.0) * ddrawn + (35.0 / 40.0) * drem
                err = np.abs(dtotal - rhs)
                max_err = max(max_err, float(err.max()))
                n_edges += 1
                new_h = sum(1 for a, b in zip(hand_eff[rx], hand_eff[rxp])
                            if b and not a)
                lost_h = sum(1 for a, b in zip(hand_eff[rx], hand_eff[rxp])
                             if a and not b)
                gained = sorted(vcaps[rxp] - vcaps[rx])
                lost = sorted(vcaps[rx] - vcaps[rxp])
                mdict = {metrics[m_i]: float(dtotal[m_i])
                         for m_i in range(len(metrics))}
                summary_rows.append({
                    "mode": mode, "variant": variant,
                    "from_vec": "".join(map(str, X)),
                    "to_vec": "".join(map(str, Xp)),
                    "add": K.LABELS[i], "remove": K.LABELS[j],
                    "n_new_effective_hands": new_h,
                    "n_lost_effective_hands": lost_h,
                    "delta_effective_terminal_any": mdict.get(
                        "effective_terminal_any"),
                    "delta_two_terminal_types": mdict.get(
                        "two_terminal_types"),
                    "delta_normal_preserved": mdict.get(
                        "effective_terminal_normal_preserved"),
                    "delta_expand": mdict.get("expand"),
                    "terminal_caps_gained": "|".join(gained),
                    "terminal_caps_lost": "|".join(lost)})
                for m_i, m in enumerate(metrics):
                    rows.append({
                        "mode": mode, "variant": variant,
                        "from_vec": "".join(map(str, X)),
                        "to_vec": "".join(map(str, Xp)),
                        "add": K.LABELS[i], "remove": K.LABELS[j],
                        "metric": m,
                        "P": float(pX_arr[m_i]),
                        "P_prime": float(pXp_arr[m_i]),
                        "delta_total": float(dtotal[m_i]),
                        "delta_drawn": float(ddrawn[m_i]),
                        "delta_remaining": float(drem[m_i]),
                        "rhs": float(rhs[m_i]),
                        "abs_err": float(err[m_i])})
    return {"mode": mode, "variant": variant, "n_edges": n_edges,
            "n_metrics": len(metrics), "n_rows": len(rows),
            "max_abs_err_identity": max_err,
            "max_abs_err_total_probability_law": max_law_err,
            "identity_ok": max_err < 1e-12,
            "total_probability_law_ok": max_law_err < 1e-12,
            "rows": rows, "summary_rows": summary_rows}


def run():
    P.utf8_stdio()
    P.ensure()
    out = {}
    all_rows = []
    all_summ = []
    for mode in K.MODES:
        key = "%s_loose" % mode
        res = analyze(mode, "loose")
        rows = res.pop("rows")
        summ = res.pop("summary_rows")
        best = max(summ, key=lambda r: r["delta_effective_terminal_any"] or 0)
        worst = min(summ, key=lambda r: r["delta_effective_terminal_any"] or 0)
        res["best_edge"] = best
        res["worst_edge"] = worst
        res["mean_delta_effective_terminal_any"] = float(np.mean(
            [r["delta_effective_terminal_any"] for r in summ]))
        out[key] = res
        all_rows.extend(rows)
        all_summ.extend(summ)
        print("REPLACEMENT", key, {k: res[k] for k in (
            "n_edges", "identity_ok", "max_abs_err_identity",
            "mean_delta_effective_terminal_any")}, flush=True)
    P.write_json("replacement_identity.json", out)
    for name, rows in (("replacement_identity.csv", all_rows),
                       ("replacement_summary.csv", all_summ)):
        with open(P.OUT / name, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
    return out


if __name__ == "__main__":
    run()
