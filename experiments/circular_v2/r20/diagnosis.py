"""Variant diagnoses: zhanji 0/100, yaosheng gaps, singleton study."""
import json
from collections import Counter

from ..r19 import coverage as CV
from ..r19 import paths as P19
from . import paths


def _static(tactics, deck_path):
    yd = __import__("experiments.circular_v2.r16.decks",
                    fromlist=["decks"]).parse_ydk(str(deck_path))
    dc = Counter(int(c) for c in yd["main"])
    ec = Counter(int(c) for c in yd["extra"])
    r = CV.CoverageEngine(tactics).evaluate(dc, extra_counts=ec)
    return {"numerator": r["numerator"], "denominator": r["denominator"],
            "percent": r["percent"]}


def _tactics(path, include_random=True):
    db = paths.read_json(path)
    out = []
    for t in db.get("tactics") or []:
        if not t.get("ok"):
            continue
        if not include_random and t.get("random_required"):
            continue
        for cl in t.get("clauses") or []:
            cl.pop("_role_ok", None)
        out.append(t)
    return out


def representative(records, n=3):
    out = []
    matched = [r for r in records if r.get("matched")]
    unmatched = [r for r in records if not r.get("matched") and
                 r.get("win_confirmed")]
    for r in (matched[:n] + unmatched[:n]):
        out.append({
            "seed": r["seed"], "opening": r["openings"]["acceptance_opening_6"],
            "matched": r["matched"], "matched_tactics": r["matched_tactics"],
            "wins": r.get("wins"), "taxonomy": r.get("taxonomy"),
            "plan_status": {k: v.get("plan_status")
                            for k, v in (r.get("per_tactic") or {}).items()},
            "B_category": (r.get("search") or {}).get("category")})
    return out


def build_diagnosis():
    audit = paths.read_json(paths.OUT / "audit_predictions.json")
    acc = P19.read_json(P19.OUT / "acceptance.json")["records"]
    fixed = _tactics(paths.OUT / "tactics_db_fixed.json")
    orig = _tactics(P19.OUT / "tactics_db_refined.json")
    out = {"variants": {}}
    for key, vs in audit["by_variant"].items():
        prof, var = key.split(":")
        rs = [r for r in audit["records"] if r["profile"] == prof and
              r["variant"] == var]
        acc_rs = [a for a in acc if a["profile"] == prof and
                  a["variant"] == var]
        deck = acc_rs[0]["self_deck"]
        acc_c = Counter(a["category"] for a in acc_rs)
        entry = {
            "n": len(rs),
            "r19_win_confirmed": acc_c.get("win_confirmed", 0),
            "r19_proven_no_win": acc_c.get("proven_no_win", 0),
            "r19_budget_exhausted": acc_c.get("budget_exhausted", 0),
            "static_old_percent": _static(orig, deck)["percent"],
            "static_fixed_percent": _static(fixed, deck)["percent"],
            "corrected_matched": vs["corrected_matched"],
            "r19_matched": vs["r19_matched"],
            "win_confirmed_audit": vs["win_confirmed"]["k"],
            "matched_win": vs["plan_over_matched"]["k"],
            "unmatched_win": sum(
                1 for r in rs if not r.get("matched") and
                r.get("win_confirmed")),
            "constraint_hit_rate": vs["constraint_hit"]["rate"],
            "classes": vs["classes"], "decompose": vs["decompose"],
            "undetermined": vs["undetermined"]["k"],
            "proven_no_win": vs["proven_no_win"]["k"],
            "b_recheck_win": vs.get("b_recheck_win", 0),
            "b_recheck_n": vs.get("b_recheck_n", 0),
            "r19_category_agreement": vs.get("r19_category_agreement"),
            "representative": representative(rs),
        }
        if key == "yaosheng:singleton":
            entry["singleton_study"] = {
                "r19_win_seeds": [a["seed"] for a in acc_rs
                                  if a["category"] == "win_confirmed"],
                "r19_proven_no_win_seeds": [
                    a["seed"] for a in acc_rs
                    if a["category"] == "proven_no_win"],
                "matched_seeds": [r["seed"] for r in rs if r.get("matched")],
                "matched_details": [
                    {"seed": r["seed"],
                     "hand": r["openings"]["acceptance_opening_6"],
                     "tactics": r["matched_tactics"],
                     "wins": r.get("wins"),
                     "taxonomy": r.get("taxonomy")}
                    for r in rs if r.get("matched")],
                "unmatched_win_details": [
                    {"seed": r["seed"],
                     "hand": r["openings"]["acceptance_opening_6"],
                     "wins": r.get("wins")}
                    for r in rs if not r.get("matched") and
                    r.get("win_confirmed")],
            }
        out["variants"][key] = entry
    # zhanji aggregate diagnosis
    z = [v for k, v in out["variants"].items() if k.startswith("zhanji:")]
    out["zhanji_zero_summary"] = {
        "r19_wins_all_variants": sum(v["r19_win_confirmed"] for v in z),
        "audit_wins_all_variants": sum(v["win_confirmed_audit"] for v in z),
        "matched_samples": sum(v["corrected_matched"] for v in z),
        "matched_wins": sum(v["matched_win"] for v in z),
        "unmatched_wins": sum(v["unmatched_win"] for v in z),
        "note": ("zhanji R19 0/100 came from the old DB matching almost no "
                 "zhanji hands (r19_matched tiny) and H1 400/5s finding none; "
                 "corrected DB matches few hands but plan T1 wins them; "
                 "unmatched zhanji hands remain unresolved at 400/5s"),
    }
    out["yaosheng_gap_summary"] = {
        k: {"static_fixed_percent": v["static_fixed_percent"],
            "constraint_hit_rate": v["constraint_hit_rate"],
            "matched_win": v["matched_win"],
            "unmatched_win": v["unmatched_win"],
            "win_confirmed_audit": v["win_confirmed_audit"],
            "r19_win_confirmed": v["r19_win_confirmed"],
            "decompose": v["decompose"]}
        for k, v in out["variants"].items() if k.startswith("yaosheng:")}
    paths.write_json(paths.OUT / "diagnosis.json", out)
    return out
