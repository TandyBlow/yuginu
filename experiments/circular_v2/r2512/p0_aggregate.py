"""P0 aggregate: old vs corrected coverage and discrepancy classes."""
import csv
import json

from experiments.circular_v2.r2512 import constants as K
from experiments.circular_v2.r2512 import p0_solve as PS
from experiments.circular_v2.r2512 import paths as P
from experiments.circular_v2.r2512 import runtime as RT
from experiments.circular_v2.r25112 import library as LB12

CAPS = ("effective_terminal_any", "caesar_2mat", "desirae_equip_seq",
        "desirae_negate_two", "rextremende_immune")


def _old_grid():
    p = P.V2 / "r25112_results" / "FOUR_CARD_GRID.csv"
    out = {}
    with open(p, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["mode"] == "strict" and r["extra"] == "loose":
                out[r["vector"]] = r
    return out


def _old_hands():
    from experiments.circular_v2.r25112 import paths as P12
    out = {}
    for h in RT.all_hands():
        hk = K.vec_key(h)
        p = P12.CACHE / "hands_strict_main_A" / (hk + ".json")
        if p.exists():
            out[hk] = json.loads(p.read_text(encoding="utf-8"))
    return out


def _old_verified():
    p = P.V2 / "r25112_results" / "engine_verified_routes.json"
    doc = json.loads(p.read_text(encoding="utf-8"))
    key = "strict|loose|main|A"
    out = {}
    for hk, caps in (doc.get(key) or {}).items():
        rows = []
        for cap, rec in caps.items():
            if rec.get("ok"):
                rows.append({"cap": cap, "deck_used": rec.get("deck_used"),
                             "extra_used": rec.get("extra_used")})
        out[hk] = rows
    return out


def _row_feasible(row, x, h):
    rem = [int(x[i]) - int(h[i]) for i in range(K.N)]
    for cid, n in (row.get("deck_used") or {}).items():
        i = K.comp_index(int(cid))
        if i is not None and int(n) > rem[i]:
            return False
    caps = {c: 2 for c in K.EXTRA_FS}
    for cid, n in (row.get("extra_used") or {}).items():
        if int(n) > caps.get(int(cid), 0):
            return False
    return True


def _old_hand_caps(hands_data, h, x, old_ver):
    hk = K.vec_key(h)
    caps = set()
    caps = set(LB12.hand_caps_detail(hands_data, x, h, "loose")[0])
    ver = set()
    for row in old_ver.get(hk) or ():
        if _row_feasible(row, x, h):
            ver.add(row["cap"])
    return caps, ver


def _classify(old_m, old_v, new_m, new_v, doc, cap):
    if new_m and new_v:
        if old_m and old_v:
            return "consistent_verified"
        if old_m and not old_v:
            return "verification_gap_closed"
        return "model_search_gain"
    if new_m and not new_v:
        eng = doc.get("engine") or {}
        relevant = [e for r, e in eng.items()
                    if cap in (e.get("route_caps") or ())]
        if relevant and all(not e.get("ok") for e in relevant):
            return "engine_rejected_route"
        if not relevant:
            return "route_not_stored_or_verified"
        return "route_mixed_not_verified"
    if old_m:
        return "old_model_false_positive"
    if doc.get("status") == "EXHAUSTED_COMPLETE":
        return "proved_unreachable"
    return "search_budget_unknown"


def aggregate(mode="strict"):
    grid = _old_grid()
    hands_old = _old_hands()
    ver_old = _old_verified()
    doc_all = {}
    summary = {}
    examples = {}
    eng_totals = {"routes": 0, "ok": 0, "rejected": 0,
                  "rejected_examples": []}
    status_counts = {}
    for vkey in K.P0_VECTORS:
        x = K.vec_from_key(vkey)
        vec = {"vector": vkey, "mode": mode, "caps": {},
               "labels": {}, "hands": {}}
        for h in RT.legal_hands(x):
            hk = K.vec_key(h)
            p = PS.cache_file(vkey, hk, mode)
            if not p.exists():
                vec["hands"][hk] = {"missing": True,
                                    "weight": RT.weight(x, h)}
                continue
            d = json.loads(p.read_text(encoding="utf-8"))
            doc_all[vkey + ":" + hk] = d
            status_counts[d.get("status")] = status_counts.get(
                d.get("status"), 0) + 1
            for rid, e in (d.get("engine") or {}).items():
                eng_totals["routes"] += 1
                if e.get("ok"):
                    eng_totals["ok"] += 1
                else:
                    eng_totals["rejected"] += 1
                    if len(eng_totals["rejected_examples"]) < 12:
                        eng_totals["rejected_examples"].append({
                            "vector": vkey, "hand": hk,
                            "route_id": rid,
                            "mismatch": e.get("mismatch"),
                            "attempts": e.get("attempts")})
            w = RT.weight(x, h)
            new_m = set(d.get("model_caps") or [])
            new_v = set()
            for e in (d.get("engine") or {}).values():
                if e.get("ok"):
                    new_v |= set(e.get("route_caps") or ())
            old_m, old_v = _old_hand_caps(hands_old, h, x, ver_old)
            hrow = {"weight": w, "status": d.get("status"),
                    "new_model": sorted(new_m & set(CAPS)),
                    "new_verified": sorted(new_v & set(CAPS)),
                    "old_model": sorted(old_m & set(CAPS)),
                    "old_verified": sorted(old_v & set(CAPS)),
                    "nd_detail": [
                        {k: x.get(k) for k in
                         ("cap", "hand_req", "filler_req", "deck_req",
                          "extra_req", "normal_used", "depth", "caps")}
                        for x in (d.get("non_dominated") or [])
                        if x.get("cap") == "effective_terminal_any"][:6],
                    "labels": {}}
            for cap in CAPS:
                nm, nv = cap in new_m, cap in new_v
                om, ov = cap in old_m, cap in old_v
                lab = _classify(om, ov, nm, nv, d, cap)
                hrow["labels"][cap] = lab
                c = vec["labels"].setdefault(cap, {})
                c[lab] = c.get(lab, 0.0) + w
                vec["caps"].setdefault(cap, {"model": 0.0, "verified": 0.0,
                                             "old_model": 0.0,
                                             "old_verified": 0.0})
                if nm:
                    vec["caps"][cap]["model"] += w
                if nv:
                    vec["caps"][cap]["verified"] += w
                if om:
                    vec["caps"][cap]["old_model"] += w
                if ov:
                    vec["caps"][cap]["old_verified"] += w
            vec["hands"][hk] = hrow
            if "effective_terminal_any" in hrow["labels"] and \
                    hrow["labels"]["effective_terminal_any"] in (
                        "verification_gap_closed", "model_search_gain",
                        "engine_rejected_route", "old_model_false_positive"):
                ex = examples.setdefault(
                    hrow["labels"]["effective_terminal_any"], [])
                if len(ex) < 8:
                    ex.append({"vector": vkey, "hand": hk, "weight": w,
                               "model_caps": sorted(new_m & set(CAPS)),
                               "verified_caps": sorted(new_v & set(CAPS)),
                               "nd_detail": hrow["nd_detail"]})
        if vkey in grid:
            row = grid[vkey]
            for cap in CAPS:
                vec["caps"].setdefault(cap, {})
                vec["caps"][cap]["grid_old_model"] = float(row.get(cap, 0))
                vec["caps"][cap]["grid_old_verified"] = float(
                    row.get(cap + "_verified", 0))
        summary[vkey] = vec
    out = {"mode": mode, "summary": summary, "examples": examples,
           "engine_totals": eng_totals, "status_counts": status_counts}
    P.write_json("p0_validation_corrected.json", out)
    return out
