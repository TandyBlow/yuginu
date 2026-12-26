"""R25.11 P3/P4/P7: per-copy, replacement and hypothesis contribution analysis."""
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
        z["vecs"], meta["conditions"]


def row_of(vecs, v):
    code = int(np.array(v, dtype=np.int64) @ POW4)
    codes = vecs @ POW4
    return int(np.where(codes == code)[0][0])


def deltas(PU, PL, vecs, keys, base_fn, i, ks=(1, 2, 3)):
    out = {}
    for k in ks:
        v1 = list(base_fn()); v1[i] = k
        v0 = list(base_fn()); v0[i] = k - 1
        if k - 1 < 0:
            continue
        r1, r0 = row_of(vecs, v1), row_of(vecs, v0)
        du = PU[r1] - PU[r0]
        dl = PL[r1] - PL[r0]
        top = np.argsort(-du)[:4]
        bot = np.argsort(du)[:4]
        out[str(k)] = {
            "vec": v1, "n_pos_U_gt_01": int((du > .01).sum()),
            "n_neg_U_lt_m01": int((du < -.01).sum()),
            "max_gain_U": float(du.max()), "max_loss_U": float(du.min()),
            "max_gain_L": float(dl.max()), "max_loss_L": float(dl.min()),
            "top_gain": [{"g": keys[j], "dU": float(du[j]),
                          "dL": float(dl[j])} for j in top],
            "top_loss": [{"g": keys[j], "dU": float(du[j]),
                          "dL": float(dl[j])} for j in bot],
            "U_minus_L_at_v1": float((PU[r1] - PL[r1]).mean()),
        }
    return out


def replacement(PU, PL, vecs, keys):
    base = [1] * K.N
    rows = []
    for i in range(K.N):
        for j in range(K.N):
            if i == j:
                continue
            v1 = list(base); v1[i] += 1; v1[j] -= 1
            if v1[i] > 3 or v1[j] < 0:
                continue
            d = PU[row_of(vecs, v1)] - PU[row_of(vecs, base)]
            dl = PL[row_of(vecs, v1)] - PL[row_of(vecs, base)]
            jmax = int(np.argmax(d))
            jmin = int(np.argmin(d))
            rows.append({
                "add": K.LABELS[i], "remove": K.LABELS[j],
                "n_pos_U_gt_01": int((d > .01).sum()),
                "n_neg_U_lt_m01": int((d < -.01).sum()),
                "max_gain_U": float(d.max()),
                "max_gain_condition": keys[jmax],
                "max_loss_U": float(d.min()),
                "max_loss_condition": keys[jmin],
                "max_gain_L": float(dl.max()),
            })
    return rows


def hypotheses(PU, PL, vecs, keys):
    out = {}
    for idx in (0, 1, 2, 3, 4, 5, 6):
        lab = K.LABELS[idx]
        iso = deltas(PU, PL, vecs, keys, lambda: [0] * K.N, idx)
        all1 = deltas(PU, PL, vecs, keys, lambda: [1] * K.N, idx)
        out[lab] = {
            "isolated": iso,
            "others_one": all1,
            "second_copy_zero_change_isolated":
                iso["2"]["max_gain_U"] <= 1e-12 and
                iso["2"]["n_neg_U_lt_m01"] == 0,
            "third_copy_zero_change_isolated":
                iso["3"]["max_gain_U"] <= 1e-12 and
                iso["3"]["n_neg_U_lt_m01"] == 0,
        }
    return out


def granularity(PU, PL, vecs, keys):
    lines = ["vec,slots,expand_U,expand_L,n_cond_U_pos,n_cond_L_pos,max_U,max_L"]
    ex = keys.index("expand") if "expand" in keys else 0
    for r in range(len(vecs)):
        v = "".join(str(int(x)) for x in vecs[r])
        lines.append("%s,%d,%.6f,%.6f,%d,%d,%.6f,%.6f" % (
            v, int(vecs[r].sum()), PU[r, ex], PL[r, ex],
            int((PU[r] > 0).sum()), int((PL[r] > 0).sum()),
            PU[r].max(), PL[r].max()))
    P.write_text("count_grid.csv", "\n".join(lines) + "\n")


def run(args):
    P.utf8_stdio(); P.ensure()
    PU, PL, vecs, keys = load(args.tag)
    h = hypotheses(PU, PL, vecs, keys)
    rep = replacement(PU, PL, vecs, keys)
    with open(P.OUT / "replacement_opportunity.csv", "w", newline="",
              encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rep[0].keys()))
        w.writeheader(); w.writerows(rep)
    granularity(PU, PL, vecs, keys)
    out = {"hypotheses": h, "replacement": rep,
           "notes": ["per-copy deltas are exact model probabilities on "
                     "fixed decks; context dependency shown by three contexts",
                     "U/L gap reflects rich vs poor remaining-deck contexts",
                     "replacement cost: one copy of remove swapped for add "
                     "at all-ones deck"]}
    P.write_json("contribution.json", out)
    print(json.dumps({
        "avg_second_zero": sum(1 for v in h.values()
                               if v["second_copy_zero_change_isolated"]),
        "n_replacements": len(rep),
        "example": rep[0] if rep else None}, ensure_ascii=False)[:900])
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="count_enumeration_strict")
    run(ap.parse_args(argv))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
