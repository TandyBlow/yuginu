"""R25.11 P2/P6/P9/P10: count-vector optimization over exact probability bounds."""
import argparse
import csv
import json

import numpy as np

from experiments.circular_v2.r2511 import constants as K
from experiments.circular_v2.r2511 import paths as P

POW4 = np.array([4 ** i for i in range(K.N)], dtype=np.int64)


def load(tag):
    z = np.load(P.OUT / (tag + "_arrays.npz"))
    meta = P.read_json(tag + "_summary.json")
    return z["P_U"].astype(np.float64), z["P_L"].astype(np.float64), \
        z["vecs"], meta["conditions"], meta


def code_index(vecs):
    codes = vecs @ POW4
    return {int(c): i for i, c in enumerate(codes)}


def slot_sweep(PU, PL, vecs, keys):
    slots = vecs.sum(axis=1)
    ex_g = keys.index("expand") if "expand" in keys else None
    exp = PU[:, ex_g] if ex_g is not None else PU.max(axis=1)
    rows = []
    for B in range(0, 22):
        m = slots <= B
        row = {"B": B, "n_le_B": int(m.sum()),
               "n_exact_B": int((slots == B).sum()),
               "expand_U_gt0_le_B": int(((exp > 0) & m).sum()),
               "expand_U_ge05_le_B": int(((exp >= .5) & m).sum()),
               "expand_L_gt0_le_B": int(((PL[:, ex_g] > 0) & m).sum())
               if ex_g is not None else 0,
               "top_expand_U": float(exp[m].max()) if m.any() else 0.0}
        rows.append(row)
    return rows


def index_metrics(PU, PL, vecs, keys):
    out = {}
    for g, key in enumerate(keys):
        i = int(np.argmax(PU[:, g]))
        out[key] = {"argmax_vec": vecs[i].tolist(),
                    "max_U": float(PU[i, g]), "max_L": float(PL[i, g])}
    return out


def champions(PU, PL, vecs, keys):
    ch = {}
    for g in range(len(keys)):
        for arr in (PU[:, g], PL[:, g]):
            i = int(np.argmax(arr))
            ch[code_index(vecs)[int(vecs[i] @ POW4)]] = None
    ids = np.array(sorted(ch))
    U, L = PU[ids], PL[ids]
    sure = np.zeros((len(ids), len(ids)), dtype=bool)
    for i in range(len(ids)):
        sure[i] = np.all(L[i][None, :] >= U - 1e-12, axis=1)
    np.fill_diagonal(sure, False)
    # strict sure dominance on every condition with any slack
    dom = {}
    for i in range(len(ids)):
        dom[int(i)] = [int(j) for j in range(len(ids)) if sure[i, j]]
    return {"n_champion_vectors": len(ids),
            "vectors": vecs[ids].tolist(),
            "sure_dominance_pairs": int(sure.sum()),
            "dominance_edges": {str(k): v for k, v in dom.items() if v}}


def interactions(PU, PL, vecs, keys, bases):
    idx = code_index(vecs)
    rows = []
    for base in bases:
        b = idx[int(np.array(base) @ POW4)]
        for i in range(K.N):
            for j in range(i + 1, K.N):
                if base[i] >= 2 or base[j] >= 2:
                    continue
                ei = list(base); ei[i] += 1
                ej = list(base); ej[j] += 1
                eij = list(base); eij[i] += 1; eij[j] += 1
                si = idx[int(np.array(ei) @ POW4)]
                sj = idx[int(np.array(ej) @ POW4)]
                sij = idx[int(np.array(eij) @ POW4)]
                iu = PU[sij] - PU[si] - PU[sj] + PU[b]
                il = PL[sij] - PL[si] - PL[sj] + PL[b]
                rows.append({
                    "base": list(base), "i": K.LABELS[i], "j": K.LABELS[j],
                    "n_pos_U": int((iu > 0.02).sum()),
                    "n_neg_U": int((iu < -0.02).sum()),
                    "max_abs_U": float(np.abs(iu).max()),
                    "n_pos_L": int((il > 0.02).sum()),
                    "n_neg_L": int((il < -0.02).sum()),
                    "max_abs_L": float(np.abs(il).max()),
                    "example_g": keys[int(np.argmax(np.abs(iu)))],
                    "example_I_U": float(iu[int(np.argmax(np.abs(iu)))]),
                })
    return rows


def greedy(PU, vecs, keys, thresh=0.05):
    base = np.zeros(K.N, dtype=np.int8)
    idx = code_index(vecs)
    chosen = []
    cur = idx[int(base @ POW4)]
    cur_set = PU[cur] >= thresh
    for _ in range(21):
        best, best_gain, best_v = None, -1, None
        for i in range(K.N):
            if base[i] >= 3:
                continue
            v = base.copy(); v[i] += 1
            row = idx[int(v @ POW4)]
            gain = int(((PU[row] >= thresh) & ~cur_set).sum())
            if gain > best_gain:
                best, best_gain, best_v = i, gain, v
        if best is None or best_gain <= 0:
            break
        base = best_v
        chosen.append(int(best))
        cur = idx[int(base @ POW4)]
        cur_set = PU[cur] >= thresh
    return {"vec": base.tolist(), "slots": int(base.sum()),
            "n_conditions_ge_thresh": int(cur_set.sum()),
            "increments": chosen}


def run(args):
    P.utf8_stdio(); P.ensure()
    PU, PL, vecs, keys, meta = load(args.tag)
    sweep = slot_sweep(PU, PL, vecs, keys)
    with open(P.OUT / "slot_analysis.csv", "w", newline="",
              encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(sweep[0].keys()))
        w.writeheader(); w.writerows(sweep)
    idxm = index_metrics(PU, PL, vecs, keys)
    ch = champions(PU, PL, vecs, keys)
    bases = [[0] * K.N, [1] * K.N]
    inter = interactions(PU, PL, vecs, keys, bases)
    with open(P.OUT / "interactions.csv", "w", newline="",
              encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(inter[0].keys()))
        w.writeheader(); w.writerows(inter)
    gr = greedy(PU, vecs, keys)
    out = {
        "n_vectors": len(vecs), "n_conditions": len(keys),
        "slot_sweep": sweep, "condition_argmax": idxm,
        "champions": ch, "greedy_coverage": gr,
        "interactions_summary": {
            "rows": len(inter),
            "max_complementarity_U": max(inter, key=lambda r: r["max_abs_U"])
            if inter else None},
        "notes": [
            "sure dominance = L_A(g) >= U_B(g) on every condition g; "
            "ambiguous partial order kept, no weighted score",
            "greedy comparator objective = count of conditions with P_U>=0.5 "
            "(unweighted set count; comparator only, not used for choice)",
        ]}
    P.write_json("count_optimization.json", out)
    print(json.dumps({"n_vec": len(vecs), "n_cond": len(keys),
                      "champions": ch["n_champion_vectors"],
                      "greedy": gr, "sweep_tail": sweep[-1]},
                     ensure_ascii=False)[:1200])
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="count_enumeration_strict")
    args = ap.parse_args(argv)
    run(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
