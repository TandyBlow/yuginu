"""R25.11 P5/P1: exact enumeration of all 4^7 count vectors."""
import argparse
import csv
import json
import time

import numpy as np

from experiments.circular_v2.r2511 import constants as K
from experiments.circular_v2.r2511 import handprob as HP
from experiments.circular_v2.r2511 import model as M
from experiments.circular_v2.r2511 import paths as P


def load_xy():
    vecs = np.array(list(K.all_vectors()), dtype=np.int8)
    codes = vecs @ M.POW4
    return vecs, codes


def run(args):
    P.utf8_stdio()
    P.ensure()
    t0 = time.time()
    doc = P.read_json(args.pruned)
    if doc is None:
        raise SystemExit("missing pruned doc: %s" % args.pruned)
    t_load = time.time() - t0
    t1 = time.time()
    cm = M.CountModel(doc, extra_cap=M_CODES.extra_cap(args))
    t_init = time.time() - t1
    t2 = time.time()
    PU, PL = cm.evaluate()
    t_eval = time.time() - t2
    vecs, codes = load_xy()
    keys = cm.cond_keys
    # P_U/P_L rows are indexed by x code; reorder to canonical vector order
    PU = PU[codes]
    PL = PL[codes]
    slots = vecs.sum(axis=1)
    np.savez_compressed(P.OUT / (args.tag + "_arrays.npz"),
                        P_U=PU.astype(np.float32),
                        P_L=PL.astype(np.float32), vecs=vecs,
                        slots=slots.astype(np.int8))
    viol = int(np.sum(PU + 1e-12 < PL))
    summary = {
        "n_vectors": int(len(vecs)), "n_conditions": len(keys),
        "n_templates_used": cm.n_templates_used,
        "seconds_load": round(t_load, 2),
        "seconds_model_init": round(t_init, 2),
        "seconds_evaluate": round(t_eval, 2),
        "sum_violations_U_lt_L": viol,
        "prob_min": float(PU.min()), "prob_max": float(PU.max()),
        "solver_time": t_eval,
    }
    cond_rows = []
    for g, key in enumerate(keys):
        u = PU[:, g]
        l = PL[:, g]
        cond_rows.append({
            "g": g, "condition": key,
            "n_U_gt0": int(np.sum(u > 0)), "n_U_ge05": int(np.sum(u >= .5)),
            "n_U_ge09": int(np.sum(u >= .9)),
            "n_L_gt0": int(np.sum(l > 0)), "n_L_ge05": int(np.sum(l >= .5)),
            "max_U": float(u.max()), "max_L": float(l.max()),
            "mean_U": float(u.mean()),
        })
    with open(P.OUT / (args.tag + "_conditions.csv"), "w",
              newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(cond_rows[0].keys()))
        w.writeheader()
        w.writerows(cond_rows)
    summary["conditions_any_positive"] = int(
        sum(1 for r in cond_rows if r["n_U_gt0"] > 0))
    summary["zero_vector_U"] = float(PU[np.all(vecs == 0, axis=1), :].max())
    summary["all_max_slots"] = int(slots.max())
    zero_key = keys[0] if keys else None
    if "expand" in keys:
        g = keys.index("expand")
        ex = PU[:, g]
        summary["expand"] = {
            "vectors_U_gt0": int(np.sum(ex > 0)),
            "vectors_U_ge05": int(np.sum(ex >= .5)),
            "vectors_U_ge09": int(np.sum(ex >= .9)),
            "vectors_L_gt0": int(np.sum(PL[:, g] > 0)),
            "by_slot": {str(s): {
                "total": int(np.sum(slots == s)),
                "U_gt0": int(np.sum((slots == s) & (ex > 0))),
                "U_ge05": int(np.sum((slots == s) & (ex >= .5))),
            } for s in range(22)},
        }
    # per-vector aggregates
    top = np.argsort(-PU.max(axis=1))[:40]
    summary["top_vectors"] = [
        {"vec": vecs[i].tolist(), "slots": int(slots[i]),
         "max_U": float(PU[i].max()), "max_L": float(PL[i].max()),
         "n_U_pos": int(np.sum(PU[i] > 0)),
         "n_L_pos": int(np.sum(PL[i] > 0))} for i in top]
    summary["tag"] = args.tag
    summary["FILLER_NEED"] = K.FILLER_NEED
    P.write_json(args.tag + "_summary.json",
                 {"summary": summary, "conditions": keys,
                  "technique_levels": {
                      "all_16384_vectors": "compiled-template exact "
                      "hypergeometric DP bounds L/U",
                      "not_verified_here": "real-engine replay of each "
                      "vector requires solver/engine pass (verify.py)"}})
    print(json.dumps(summary, ensure_ascii=False)[:1600])
    return summary


class M_CODES:
    @staticmethod
    def extra_cap(args):
        return tuple(int(x) for x in args.extra_cap.split(","))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--pruned", default="route_pruned_strict.json")
    ap.add_argument("--extra-cap", default="1,1,1,2")
    ap.add_argument("--tag", default="count_enumeration_strict")
    args = ap.parse_args(argv)
    run(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
