"""P9 verified lower bound, proven-unreachable upper complement, unknown mass."""
import csv
import json

import numpy as np

from experiments.circular_v2.r25112 import constants as K
from experiments.circular_v2.r25112 import handspace as HS
from experiments.circular_v2.r25112 import paths as P

CAPS = ("effective_terminal_any", "caesar_2mat", "desirae_negate_two",
        "rextremende_immune")


def _statuses(mode):
    out = []
    for h in HS.HANDS:
        p = P.CACHE / ("hands_%s_main_A" % mode) / (K.hand_key(h) + ".json")
        if p.exists():
            d = json.loads(p.read_text(encoding="utf-8"))
            out.append(d.get("status"))
        else:
            out.append("MISSING")
    return out


def _weight_matrix():
    W = np.zeros((HS.N_X, HS.N_HANDS), dtype=np.float64)
    for xi, x in enumerate(HS.VECTORS):
        for hi, h in enumerate(HS.HANDS):
            W[xi, hi] = HS.weight(x, h) / HS.C40_5
    return W


def run():
    P.utf8_stdio()
    P.ensure()
    W = _weight_matrix()
    summary, rows = {}, []
    for mode in K.MODES:
        for variant in ("base", "loose"):
            key = "%s_%s" % (mode, variant)
            arr = json.loads((P.CACHE / ("count_arrays_%s_%s.json" %
                                         (mode, variant))).read_text(
                                             encoding="utf-8"))
            caps = arr["caps"]
            idx = {c: i for i, c in enumerate(caps)}
            pm = np.array(arr["P_model"])
            pv = np.array(arr["P_verified"])
            pd = np.array(arr["P_dead"])
            st = _statuses(mode)
            smass = {}
            for s in sorted(set(st)):
                cols = [i for i, x in enumerate(st) if x == s]
                smass[s] = W[:, cols].sum(axis=1)
            cfg = {"statuses": {s: st.count(s) for s in sorted(set(st))},
                   "status_mass_mean": {s: float(v.mean())
                                        for s, v in smass.items()},
                   "caps": {}}
            for c in CAPS:
                if c not in idx:
                    continue
                j = idx[c]
                L = pv[:, j]
                M = pm[:, j]
                D = pd[:, j]
                U = 1.0 - D
                unk = U - L
                cat = {
                    "verified_reachable": L,
                    "model_only_unverified": M - L,
                    "proven_unreachable": D,
                    "unknown": 1.0 - M - D}
                cfg["caps"][c] = {
                    "mean_L": float(L.mean()), "mean_model": float(M.mean()),
                    "mean_U": float(U.mean()), "mean_unknown": float(
                        unk.mean()),
                    "max_unknown": float(unk.max()),
                    "argmax_unknown_vec":
                        [int(v) for v in HS.VECTORS[int(unk.argmax())]],
                    "min_L": float(L.min()), "max_L": float(L.max()),
                    "category_mean": {k: float(v.mean())
                                      for k, v in cat.items()},
                    "violations_verified_gt_model": int(
                        (L > M + 1e-12).sum()),
                    "violations_model_gt_upper": int(
                        (M + D > 1.0 + 1e-12).sum()),
                }
                for xi, x in enumerate(HS.VECTORS):
                    rows.append({
                        "mode": mode, "variant": variant,
                        "vector": "".join(map(str, x)),
                        "slots": sum(x), "cap": c,
                        "L_verified": float(L[xi]),
                        "model_reachable": float(M[xi]),
                        "proven_unreachable": float(D[xi]),
                        "U_upper": float(U[xi]),
                        "unknown": float(unk[xi]),
                        "status_mass_budget_exhausted":
                            float(smass.get("BUDGET_EXHAUSTED",
                                            np.zeros(len(smass)))[xi])
                        if smass else 0.0,
                        "status_mass_depth_bounded":
                            float(smass.get("DEPTH_BOUNDED",
                                            np.zeros(len(smass)))[xi])
                        if smass else 0.0,
                        "status_mass_exhausted_complete":
                            float(smass.get("EXHAUSTED_COMPLETE",
                                            np.zeros(len(smass)))[xi])
                        if smass else 0.0})
            summary[key] = cfg
            et = cfg["caps"].get("effective_terminal_any", {})
            print("BOUNDS", key, "meanL", round(et.get("mean_L", 0), 4),
                  "meanModel", round(et.get("mean_model", 0), 4),
                  "meanU", round(et.get("mean_U", 0), 4),
                  "meanUnknown", round(et.get("mean_unknown", 0), 4),
                  "maxUnknown", round(et.get("max_unknown", 0), 4),
                  flush=True)
    P.write_json("bounds_mass.json", summary)
    with open(P.OUT / "bounds_mass.csv", "w", newline="",
              encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    return summary


if __name__ == "__main__":
    run()
