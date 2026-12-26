"""P7 per-card copy counterfactuals 0->1->2->3 with hand and route evidence."""
import csv
import json

import numpy as np

from experiments.circular_v2.r25112 import constants as K
from experiments.circular_v2.r25112 import handspace as HS
from experiments.circular_v2.r25112 import library as LB
from experiments.circular_v2.r25112 import paths as P
from experiments.circular_v2.r25112 import route_lib as RL

METRICS = ("effective_terminal_any", "two_terminal_types",
           "effective_terminal_normal_preserved", "expand",
           "rextremende_immune")


def _load(mode, variant):
    d = json.loads((P.CACHE / ("count_arrays_%s_%s.json" %
                               (mode, variant))).read_text(encoding="utf-8"))
    return (d["caps"], {c: i for i, c in enumerate(d["caps"])},
            np.array(d["P_model"]), np.array(d["P_verified"]))


def _vidx(v):
    return HS.VECTORS.index(tuple(v))
def _verified_doc():
    p = P.OUT / "engine_verified_routes.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
def _route_trace(mode, hk, cap):
    p = RL.hand_file(mode, tuple(int(c) for c in hk), "main", "A")
    if not p.exists():
        return None
    d = json.loads(p.read_text(encoding="utf-8"))
    r = ((d.get("evidence") or {}).get("loose") or {}).get(cap)
    if r is None:
        return None
    return {"route_id": r.get("route_id"),
            "steps": [{k: s.get(k) for k in
                       ("op", "card", "effect", "target", "materials",
                        "discard", "search", "targets", "or_op")
                       if s.get(k) is not None}
                      for s in r.get("steps") or ()],
            "final_zones": r.get("final_zones"),
            "deck_used": r.get("deck_used"),
            "extra_used": r.get("extra_used")}

def _bits_for(hidx, hi, x, h, cap_idx):
    rem = [x[k] - h[k] for k in range(K.N)]
    bits = 0
    for dv, b in hidx[hi]:
        if all(dv[k] <= rem[k] for k in range(K.N)):
            bits |= b
    return LB._derive(bits, cap_idx)


def _marginal_evidence(mode, variant, v0, v1, cap, hidx, names, cap_idx):
    vd = (_verified_doc().get("%s|%s|main|A" % (mode, variant)) or {})
    capj = cap_idx[cap]
    cands = []
    for hi, h in enumerate(HS.HANDS):
        w1 = HS.weight(v1, h)
        if w1 <= 0:
            continue
        b1 = _bits_for(hidx, hi, v1, h, cap_idx)
        if not ((b1 >> capj) & 1):
            continue
        b0 = _bits_for(hidx, hi, v0, h, cap_idx)
        if (b0 >> capj) & 1:
            continue
        diff = sorted(names[k] for k in range(len(names))
                      if ((b1 >> k) & 1) and not ((b0 >> k) & 1))
        cands.append((w1, h, diff))
    cands.sort(key=lambda x: -x[0])
    out = {"marginal_hand_mass": sum(w for w, _, _ in cands) / HS.C40_5,
           "n_marginal_hands": len(cands), "examples": []}
    for w, h, diff in cands[:6]:
        hk = K.hand_key(h)
        vcaps = vd.get(hk) or {}
        pick = None
        order = ["effective_terminal_any", "two_terminal_types"] +             [c for c in sorted(diff) if c not in
             ("effective_terminal_any", "two_terminal_types")]
        for c in order:
            if c not in diff:
                continue
            rec = vcaps.get(c)
            if rec and rec.get("ok") and LB.evidence_feasible(
                    rec, h, v1, variant):
                pick = (c, rec)
                break
        ex = {"hand": list(h), "hand_key": hk,
              "hand_names": {K.NAMES_ZH[i]: int(h[i])
                             for i in range(K.N) if h[i] > 0},
              "weight": w / HS.C40_5,
              "caps_only_with_extra_copy": diff[:12]}
        if pick:
            c, rec = pick
            ex["verified_cap"] = c
            ex["verified_route_id"] = rec.get("route_id")
            ex["route_trace"] = _route_trace(mode, hk, c)
        out["examples"].append(ex)
    return out


def analyze(mode, variant):
    caps, idx, pm, pv = _load(mode, variant)
    hands = LB.load_hands(mode, "main", "A")
    gm = LB.global_groups(hands)
    all_caps = set(LB.DERIVED_CAPS)
    for cs in gm.values():
        all_caps.update(cs)
    names, cap_idx = LB._bit_index(all_caps)
    hidx = LB.build_hand_index(gm, variant, cap_idx)
    out = {"cards": {}, "config": {"mode": mode, "variant": variant}}
    rows = []
    for i, cid in enumerate(K.COMPONENTS):
        lab = K.LABELS[i]
        out["cards"][lab] = {"cid": int(cid), "name_zh": K.NAMES_ZH[i],
                             "steps": {}}
        for k in (1, 2, 3):
            deltas = {}
            best_gain = None
            for m in METRICS:
                if m not in idx:
                    continue
                j = idx[m]
                vals = []
                for ov in HS.VECTORS:
                    if ov[i] != 0:
                        continue
                    v0 = tuple(ov[:i] + (k - 1,) + ov[i + 1:])
                    v1 = tuple(ov[:i] + (k,) + ov[i + 1:])
                    r0, r1 = _vidx(v0), _vidx(v1)
                    dU = float(pm[r1, j] - pm[r0, j])
                    dV = float(pv[r1, j] - pv[r0, j])
                    vals.append((dU, dV, v0, v1))
                dU_arr = np.array([x[0] for x in vals])
                top = vals[int(dU_arr.argmax())]
                bot = vals[int(dU_arr.argmin())]
                deltas[m] = {
                    "n_contexts": len(vals),
                    "n_pos": int((dU_arr > 1e-9).sum()),
                    "n_neg": int((dU_arr < -1e-9).sum()),
                    "max_gain": top[0], "max_gain_verified": top[1],
                    "max_gain_context_v0": list(top[2]),
                    "max_gain_context_v1": list(top[3]),
                    "max_loss": bot[0],
                    "max_loss_context_v1": list(bot[3])}
                if m == "effective_terminal_any":
                    best_gain = top
                rows.append({
                    "mode": mode, "variant": variant, "card": lab,
                    "cid": int(cid), "copy_k": k, "metric": m,
                    "n_pos": deltas[m]["n_pos"],
                    "n_neg": deltas[m]["n_neg"],
                    "max_gain": deltas[m]["max_gain"],
                    "max_gain_verified": deltas[m]["max_gain_verified"],
                    "max_gain_context_v1": "".join(
                        map(str, deltas[m]["max_gain_context_v1"]))})
            step = {"deltas": deltas}
            if best_gain is not None:
                ev = _marginal_evidence(mode, variant,
                                        best_gain[2], best_gain[3],
                                        "effective_terminal_any",
                                        hidx, names, cap_idx)
                ev["context_v0"] = list(best_gain[2])
                ev["context_v1"] = list(best_gain[3])
                ev["delta_model"] = best_gain[0]
                ev["delta_verified"] = best_gain[1]
                step["engine_evidence"] = ev
            out["cards"][lab]["steps"][str(k)] = step
    return out, rows


def run():
    P.utf8_stdio()
    P.ensure()
    out = {}
    rows = []
    for mode in K.MODES:
        for variant in ("loose",):
            key = "%s_%s" % (mode, variant)
            res, rr = analyze(mode, variant)
            out[key] = res
            rows.extend(rr)
            print("COPY", key,
                  {lab: {k: v["deltas"].get("effective_terminal_any", {}).get(
                      "n_pos") for k, v in rec["steps"].items()}
                   for lab, rec in res["cards"].items()}, flush=True)
    P.write_json("copy_contribution.json", out)
    with open(P.OUT / "copy_contribution.csv", "w", newline="",
              encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    return out


if __name__ == "__main__":
    run()
