"""P6 budget sweep B=0..12, dominance, and B=3..10 representative counts."""
import csv
import json

import numpy as np

from experiments.circular_v2.r25112 import constants as K
from experiments.circular_v2.r25112 import handspace as HS
from experiments.circular_v2.r25112 import paths as P

METRICS = ("effective_terminal_any", "effective_terminal_normal_preserved",
           "two_terminal_types", "protection_any", "next_turn_resource",
           "expand")
REPS = ("effective_terminal_any", "effective_terminal_normal_preserved",
        "two_terminal_types", "rextremende_immune", "expand")


def load(mode, variant):
    p = P.CACHE / ("count_arrays_%s_%s.json" % (mode, variant))
    d = json.loads(p.read_text(encoding="utf-8"))
    return (d["caps"], {c: i for i, c in enumerate(d["caps"])},
            np.array(d["P_model"]), np.array(d["P_verified"]),
            np.array(d["P_dead"]))


def _vec(x):
    return [int(v) for v in x]


def _card_counts(vec):
    return {K.NAMES_ZH[i]: int(vec[i]) for i in range(K.N)}


def _dominates(a, b):
    return bool(np.all(a >= b - 1e-15) and np.any(a > b + 1e-15))


def analyze_config(mode, variant):
    caps, idx, pm, pv, pd = load(mode, variant)
    vecs = [tuple(x) for x in HS.VECTORS]
    slots = np.array([sum(v) for v in vecs])
    et = idx["effective_terminal_any"]
    met_idx = [idx[m] for m in METRICS if m in idx]
    sweep = []
    for b in range(0, 13):
        for kind, mask in (("exact", slots == b), ("le", slots <= b)):
            if not mask.any():
                continue
            js = np.where(mask)[0]
            colm = pm[js, et]
            colv = pv[js, et]
            im = js[int(colm.argmax())]
            imv = js[int(colv.argmax())]
            sweep.append({
                "mode": mode, "variant": variant, "budget": b,
                "kind": kind, "n_vectors": int(mask.sum()),
                "max_model_effective_terminal": float(colm.max()),
                "mean_model_effective_terminal": float(colm.mean()),
                "min_model_effective_terminal": float(colm.min()),
                "argmax_model_vector": _vec(vecs[im]),
                "argmax_model_cards": _card_counts(vecs[im]),
                "max_verified_effective_terminal": float(colv.max()),
                "argmax_verified_vector": _vec(vecs[imv]),
                "mean_dead_effective_terminal": float(pd[js, et].mean())})
    reps = {}
    for b in range(3, 11):
        mask = slots == b
        if not mask.any():
            continue
        js = np.where(mask)[0]
        row = {}
        for m in REPS:
            if m not in idx:
                continue
            j = idx[m]
            i = js[int(pm[js, j].argmax())]
            row[m] = {"vector": _vec(vecs[i]),
                      "cards": _card_counts(vecs[i]),
                      "P_model": float(pm[i, j]),
                      "P_verified": float(pv[i, j]),
                      "P_dead": float(pd[i, j])}
        reps[str(b)] = row
    mat = pm[:, met_idx]
    nd = []
    for i in range(len(vecs)):
        if not any(i != j and _dominates(mat[j], mat[i])
                   for j in range(len(vecs))):
            nd.append({
                "vector": _vec(vecs[i]), "slots": int(slots[i]),
                "cards": _card_counts(vecs[i]),
                "metrics": {METRICS[k]: float(mat[i, k])
                            for k in range(len(METRICS))}})
    return {"sweep": sweep, "representatives_exact_B3_10": reps,
            "non_dominated_count": len(nd), "non_dominated": nd,
            "dominance_metrics": list(METRICS),
            "mean_effective_terminal_verified": float(
                pv[:, et].mean()),
            "max_verified_effective_terminal": float(pv[:, et].max())}


def run():
    P.utf8_stdio()
    P.ensure()
    out = {}
    sweep_rows = []
    nd_rows = []
    for mode in K.MODES:
        for variant in ("base", "loose"):
            key = "%s_%s" % (mode, variant)
            res = analyze_config(mode, variant)
            out[key] = res
            sweep_rows.extend(res["sweep"])
            for r in res["non_dominated"]:
                nd_rows.append({"mode": mode, "variant": variant,
                                "vector": "".join(map(str, r["vector"])),
                                "slots": r["slots"],
                                **r["metrics"]})
            print("BUDGET", key, "max_model",
                  max(x["max_model_effective_terminal"] for x in res["sweep"]),
                  "max_verified", res["max_verified_effective_terminal"],
                  "nd", res["non_dominated_count"], flush=True)
    P.write_json("budget_sweep.json", out)
    with open(P.OUT / "budget_sweep.csv", "w", newline="",
              encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(sweep_rows[0].keys()))
        w.writeheader()
        w.writerows(sweep_rows)
    with open(P.OUT / "non_dominated.csv", "w", newline="",
              encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(nd_rows[0].keys()))
        w.writeheader()
        w.writerows(nd_rows)
    return out


if __name__ == "__main__":
    run()
