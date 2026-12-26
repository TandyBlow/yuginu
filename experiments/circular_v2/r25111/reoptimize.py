"""R25.11.1 P9: re-compare count vectors under corrected condition sets."""
import argparse
import json

import numpy as np

from experiments.circular_v2.r2511 import constants as K
from experiments.circular_v2.r25111 import paths as P

RES_DROP = {"expand", "normal_unused", "lethal"}
RES_PREF = ("hand_ge", "field_ge", "grave_lf_ge")


def _class(k):
    if k.startswith(("reach:", "legal:", "total_ge:", "legal_ge:", "joint_",
                     "cat_", "beh_", "hand_ge_reach", "hand_ge_legal")):
        return "capability"
    return "resource"


def _pareto_upper(U):
    order = np.argsort(-U.sum(axis=1))
    kept = []
    kept_rows = []
    for i in order:
        v = U[i]
        if kept_rows and any(np.all(w >= v - 1e-12) for w in kept_rows):
            continue
        kept.append(int(i))
        kept_rows.append(v)
    return kept


def _sure_dom(U, L, cols):
    """Count vectors i with L[i] >= U[j] on cols for some j (strict)."""
    act = np.where(U.max(axis=1) > 0)[0]
    if not len(act):
        return 0, []
    kept = _pareto_upper(U[act][:, cols])
    cand = act[kept]
    A = U[cand][:, cols]
    B = L[cand][:, cols]
    dom = []
    for ii in range(len(cand)):
        if np.any(np.all(B[ii] >= A, axis=1) &
                  np.any(B[ii] > A, axis=1)):
            dom.append(int(cand[ii]))
    return len(dom), dom


def run(args):
    P.utf8_stdio(); P.ensure()
    base = P.OUT.parent / "r2511_results"
    z = np.load(base / "count_enumeration_strict_arrays.npz")
    U = z["P_U"].astype(float)
    L = z["P_L"].astype(float)
    vecs = z["vecs"]
    meta = json.loads((base / "count_enumeration_strict_summary.json")
                      .read_text(encoding="utf-8"))
    keys = meta["conditions"]
    allc = list(range(len(keys)))
    no_exp = [i for i, k in enumerate(keys) if k != "expand"]
    cap_cols = [i for i, k in enumerate(keys) if _class(k) == "capability"]
    cap_no_res = [i for i, k in enumerate(keys)
                  if _class(k) == "capability" and k not in RES_DROP and
                  not k.startswith(RES_PREF)]
    stages = {"A_old_185": allc, "B_no_expand": no_exp,
              "C_capability_only": cap_cols,
              "C2_capability_no_resource": cap_no_res}
    out = {"n_vectors": int(len(vecs)),
           "condition_counts": {k: len(v) for k, v in stages.items()},
           "stages": {}}
    for name, cols in stages.items():
        Us, Ls = U[:, cols], L[:, cols]
        n_dom, dom = _sure_dom(Us, Ls, list(range(len(cols))))
        pos = (Us > 0).sum(axis=1)
        order = np.lexsort((-Us.sum(axis=1), -pos))
        top = []
        for i in order[:10]:
            if Us[i].max() <= 0:
                continue
            top.append({"vec": vecs[i].tolist(),
                        "slots": int(vecs[i].sum()),
                        "n_pos": int(pos[i]),
                        "sum_U": round(float(Us[i].sum()), 4),
                        "max_U": round(float(Us[i].max()), 4),
                        "duanzao": int(vecs[i][0])})
        champ_zero = int(sum(1 for i in range(len(vecs))
                             if (Us[i] > 0).any() and vecs[i][0] == 0 and
                             not any((i in dom,))))
        out["stages"][name] = {
            "n_dominated_sure": n_dom, "top": top,
            "top_duanzao_lt3": int(sum(1 for t in top if t["duanzao"] < 3)),
            "max_duanzao_in_top": int(max((t["duanzao"] for t in top),
                                          default=0)),
            "n_vectors_any_pos": int(((Us > 0).any(axis=1)).sum()),
            "n_vectors_all_zero": int((Us.max(axis=1) <= 0).sum()),
        }
    # component marginal effect under C2 on old arrays
    marg = {}
    for i, c in enumerate(K.LABELS):
        m = vecs[:, i]
        best = U[:, cap_no_res].max(axis=1) if cap_no_res else U[:, 0]
        marg[c] = {str(int(k)): round(float(best[m == k].max()), 4)
                   if (m == k).any() else None for k in range(4)}
    out["C2_best_by_copy_count"] = marg
    P.write_json("count_reopt_old_arrays.json", out)
    print(json.dumps(out["stages"], ensure_ascii=False)[:1500])
    return out


def main(argv=None):
    argparse.ArgumentParser().parse_args(argv)
    run(None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
