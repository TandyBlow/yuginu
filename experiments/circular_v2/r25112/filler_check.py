"""Compare neutral filler sets A and B for model/engine consistency."""
import json

import numpy as np

from experiments.circular_v2.r25112 import constants as K
from experiments.circular_v2.r25112 import enumerate_counts as EC
from experiments.circular_v2.r25112 import library as LB
from experiments.circular_v2.r25112 import paths as P
from experiments.circular_v2.r25112 import route_lib as RL
from experiments.circular_v2.r25112 import handspace as HS


def _status_counts(mode, filler):
    out = {}
    for h in HS.HANDS:
        p = RL.hand_file(mode, h, "main", filler)
        s = "MISSING"
        if p.exists():
            s = json.loads(p.read_text(encoding="utf-8")).get("status")
        out[s] = out.get(s, 0) + 1
    return out


def _eval(mode, filler):
    if not RL.hand_file(mode, HS.HANDS[0], "main", filler).exists():
        return None
    hands = LB.load_hands(mode, "main", filler)
    out = {}
    for variant in ("base", "loose"):
        verified = EC.load_verified(mode, variant, "main", filler)
        res = LB.evaluate(hands, variant=variant, verified=verified)
        out[variant] = res
    return out


def run():
    P.utf8_stdio()
    P.ensure()
    out = {"comparison": {}}
    for mode in K.MODES:
        a = _eval(mode, "A")
        b = _eval(mode, "B")
        key = mode
        if b is None:
            out["comparison"][key] = {"available": False,
                                      "reason": "filler B cache missing"}
            continue
        rec = {"available": True,
               "status_a": _status_counts(mode, "A"),
               "status_b": _status_counts(mode, "B"),
               "variants": {}}
        for variant in ("base", "loose"):
            ca = a[variant]["caps"]
            cb = b[variant]["caps"]
            names = sorted(set(ca) | set(cb))
            ia = {c: i for i, c in enumerate(ca)}
            ib = {c: i for i, c in enumerate(cb)}
            diff = np.zeros((HS.N_X, len(names)))
            diffv = np.zeros((HS.N_X, len(names)))
            diffd = np.zeros((HS.N_X, len(names)))
            for j, c in enumerate(names):
                am = a[variant]["P_model"][:, ia[c]] if c in ia \
                    else np.zeros(HS.N_X)
                bm = b[variant]["P_model"][:, ib[c]] if c in ib \
                    else np.zeros(HS.N_X)
                av = a[variant]["P_verified"][:, ia[c]] if c in ia \
                    else np.zeros(HS.N_X)
                bv = b[variant]["P_verified"][:, ib[c]] if c in ib \
                    else np.zeros(HS.N_X)
                ad = a[variant]["P_dead"][:, ia[c]] if c in ia \
                    else np.zeros(HS.N_X)
                bd = b[variant]["P_dead"][:, ib[c]] if c in ib \
                    else np.zeros(HS.N_X)
                diff[:, j] = np.abs(am - bm)
                diffv[:, j] = np.abs(av - bv)
                diffd[:, j] = np.abs(ad - bd)
            rec["variants"][variant] = {
                "n_caps_a": len(ca), "n_caps_b": len(cb),
                "max_abs_diff_model": float(diff.max()),
                "mean_abs_diff_model": float(diff.mean()),
                "max_abs_diff_verified": float(diffv.max()),
                "max_abs_diff_dead": float(diffd.max()),
                "n_vector_cap_diff_gt_1e12": int((diff > 1e-12).sum()),
                "n_groups_a": a[variant]["n_groups"],
                "n_groups_b": b[variant]["n_groups"],
                "identical_model": bool(diff.max() < 1e-12)}
        out["comparison"][key] = rec
        print("FILLER", key,
              {v: {"max_diff": rec["variants"][v]["max_abs_diff_model"],
                   "identical": rec["variants"][v]["identical_model"]}
               for v in ("base", "loose")}, flush=True)
    P.write_json("filler_consistency.json", out)
    return out


if __name__ == "__main__":
    run()
