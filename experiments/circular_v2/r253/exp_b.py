"""Experiment B: budget curves 1..20 from the exact 5-candidate grid."""
from collections import defaultdict

from . import common as CM
from . import deck as D
from . import paths as P

XKEYS = ["x0", "x1", "x2", "x3", "x4"]


def _cfg(r):
    return (r["x0"], r["x1"], r["x2"], r["x3"], r["x4"],
            r["s_eq"], r["s_m"])


def _detail(r, db, classes, sw):
    xd = {c: int(r[f"x{i}"]) for i, c in enumerate(D.CANDIDATES_5)}
    sup = {D.EQUATION: int(r["s_eq"]), D.MAGE: int(r["s_m"])}
    vec = D.deck_class_vector(xd, sup, classes)
    ev = sw.evaluate(vec, per_tactic=True)
    active = set(ev["active_tactics"])
    verified = sum(1 for t in sw.tactics
                   if t.get("id") in active and
                   t.get("meta", {}).get("engine_verified"))
    pat = ev["numerator"] + ev["failure_breakdown"].get(
        "hand_satisfied_deck_missing", 0)
    return {
        "num": ev["numerator"], "p": ev["probability"],
        "pat_num": pat,
        "deck_missing": ev["failure_breakdown"].get(
            "hand_satisfied_deck_missing", 0),
        "hand_miss": ev["failure_breakdown"].get("hand_pattern_miss", 0),
        "dup_all_rate": ev["dup_all_weight"] / ev["denominator"],
        "dup_cov_rate": (ev["dup_covered_weight"] / ev["numerator"]
                         if ev["numerator"] else 0.0),
        "dup_covered_weight": ev["dup_covered_weight"],
        "deck_exhaust_rate": (ev["failure_breakdown"].get(
            "hand_satisfied_deck_missing", 0) / pat if pat else 0.0),
        "overlap_weight": ev["overlap_weight"],
        "active_tactics": sorted(active), "n_active": len(active),
        "n_active_verified": verified, "unknown_weight": 0,
        "cards": D.spec_text(xd, sup),
    }


def analyze(grid, db, save=True):
    rows = grid["rows"]
    meta = grid["meta"]
    classes = meta["class_cids"]
    sw = CM.get_sweep(db["tactics"], classes, db["version"])
    by_slots = defaultdict(list)
    for r in rows:
        by_slots[int(r["slots"])].append(r)
    budgets, prev_le, prev_eq = [], None, None
    for B in range(1, 21):
        cand_le = [r for s in range(0, B + 1) for r in by_slots.get(s, [])]
        cand_eq = list(by_slots.get(B, []))
        for mode, cand in (("le", cand_le), ("eq", cand_eq)):
            if not cand:
                budgets.append({"budget": B, "mode": mode, "feasible": False})
                continue
            mx = max(r["numerator"] for r in cand)
            ties = [r for r in cand if r["numerator"] == mx]
            if mode == "le":
                rep = min(ties, key=lambda r: (r["slots"], _cfg(r)))
            else:
                rep = min(ties, key=_cfg)
            det = _detail(rep, db, classes, sw)
            prev = prev_le if mode == "le" else prev_eq
            prev_active = set(prev["active_tactics"]) if prev else set()
            new_t = sorted(set(det["active_tactics"]) - prev_active)
            entry = {
                "budget": B, "mode": mode, "feasible": True,
                "x": [rep[f"x{i}"] for i in range(5)],
                "s_eq": rep["s_eq"], "s_m": rep["s_m"],
                "slots": rep["slots"], "extra_slots_needed": 1,
                "cards": det["cards"], "numerator": det["num"],
                "denominator": rep["denominator"], "probability": det["p"],
                "pattern_numerator": det["pat_num"],
                "pattern_probability": det["pat_num"] / rep["denominator"],
                "deck_missing_weight": det["deck_missing"],
                "hand_miss_weight": det["hand_miss"],
                "deck_exhaustion_rate": det["deck_exhaust_rate"],
                "duplicate_draw_rate_all": det["dup_all_rate"],
                "duplicate_draw_rate_success": det["dup_cov_rate"],
                "duplicate_covered_weight": det["dup_covered_weight"],
                "overlap_weight": det["overlap_weight"],
                "n_active_tactics": det["n_active"],
                "n_active_verified": det["n_active_verified"],
                "unknown_weight": det["unknown_weight"],
                "unknown_rate": 0.0,
                "new_tactics_count": len(new_t),
                "new_tactics": new_t,
                "numerator_delta_vs_prev": (
                    det["num"] - prev["num"] if prev else det["num"]),
                "probability_delta_vs_prev": (
                    det["p"] - prev["p"] if prev else det["p"]),
                "tie_count": len(ties),
                "tied_configs": [
                    {"x": [r[f"x{i}"] for i in range(5)],
                     "s_eq": r["s_eq"], "s_m": r["s_m"],
                     "slots": r["slots"]} for r in ties[:50]],
            }
            budgets.append(entry)
            if mode == "le":
                prev_le = det
            else:
                prev_eq = det
    # representative YDKs
    ydk_files = {}
    wanted = {5, 8, 10, 12, 15, 20}
    for e in budgets:
        if not e.get("feasible"):
            continue
        if e["mode"] == "le" and e["budget"] in wanted:
            key = f"budget_le_{e['budget']:02d}"
            xd = {c: e["x"][i] for i, c in enumerate(D.CANDIDATES_5)}
            sup = {D.EQUATION: e["s_eq"], D.MAGE: e["s_m"]}
            deck = D.build_deck(xd, sup)
            ydk_files[key] = str(D.write_deck_ydk(key + ".ydk", deck))
    out = {
        "schema": "r253_exp_b_v1", "db_version": meta["db_version"],
        "extra_budget_note": ("all tactics need E={88021907}; "
                              "B_extra>=1 fixed (15 extra slots base deck)"),
        "extra_budget_rule": "B_extra=0 => P=0; B_extra>=1 identical",
        "budgets": budgets, "ydk_files": ydk_files,
    }
    if save:
        csv_rows = []
        for e in budgets:
            if not e.get("feasible"):
                continue
            csv_rows.append({k: e[k] for k in (
                "budget", "mode", "slots", "x", "s_eq", "s_m", "cards",
                "numerator", "probability", "pattern_numerator", "numerator_delta_vs_prev",
                "probability_delta_vs_prev", "n_active_tactics",
                "n_active_verified", "new_tactics_count",
                "duplicate_draw_rate_all", "duplicate_draw_rate_success",
                "deck_exhaustion_rate", "tie_count", "unknown_rate")})
        P.write_csv("exp_b_budgets.csv", csv_rows, list(csv_rows[0].keys()))
        P.write_json("results_exp_b.json", out)
    return out


def main():
    db = CM.load_db()
    grid = P.read_json(P.ensure() / "grid5.json")
    out = analyze(grid, db)
    for e in out["budgets"]:
        if e.get("feasible") and e["mode"] == "le":
            print(e["budget"], e["slots"], e["x"], e["s_eq"], e["s_m"],
                  e["numerator"], round(e["probability"], 5),
                  "new", e["new_tactics_count"], "ties", e["tie_count"],
                  "dup", round(e["duplicate_draw_rate_success"], 3),
                  "exh", round(e["deck_exhaustion_rate"], 3))


if __name__ == "__main__":
    main()
