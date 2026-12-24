"""Layered evidence for tactics; counts and intervals, no invented scores."""
import json
from collections import Counter

from ..r19 import paths as P19
from . import paths
from .paths import wilson


def _rate(k, n):
    return {"k": int(k), "n": int(n),
            "rate": round(k / n, 6) if n else None,
            "ci95": wilson(k, n) if n else None}


def _load(name, default=None):
    for p in (paths.OUT / name, P19.OUT / name):
        if p.exists():
            return P19.read_json(p)
    return default


def subset_domain(tactic_id):
    rows = []
    cv = _load("constraint_validation.json")
    if not cv:
        return None
    for r in cv["rounds"][0]["rows"]:
        if r["tactic_id"] == tactic_id and r["source"] == "subset_experiment":
            rows.append(r)
    if not rows:
        return None
    ok_pred = sum(1 for r in rows if bool(r["predicted"]) == bool(r["engine_ok"]))
    return {
        "domain": "all 64 subsets of the source 6-card opening positions",
        "n": len(rows), "matches": ok_pred,
        "accuracy": round(ok_pred / len(rows), 6),
        "claim": "static clause predicts semantic replay of the source route",
        "note": "not a domain proof of win existence; full replan may win elsewhere",
        "mismatches": [r for r in rows if bool(r["predicted"]) != bool(r["engine_ok"])],
    }


def compute_evidence():
    db = _load("tactics_db_fixed.json") or _load("tactics_db_refined.json")
    if not db:
        return {}
    tactics = [t for t in db.get("tactics") or [] if t.get("ok")]
    audit = _load("audit_predictions.json") or {}
    records = audit.get("records") or []
    cross = _load("cross_build_audit.json") or {}
    valfp = _load("validation_fp_audit.json") or {}
    stats = {t["tactic_id"]: {
        "matched_samples": 0, "direct_attempts": 0, "direct_successes": 0,
        "semantic_attempts": 0, "semantic_successes": 0,
        "plan_attempts": 0, "plan_successes": 0,
        "substitution_attempts": 0, "substitution_successes": 0,
        "route_counterexamples": 0, "win_counterexamples": 0,
        "transfer_attempts": 0, "transfer_successes": 0,
        "variants": Counter(), "failure_classes": Counter()} for t in tactics}
    for r in records:
        per = r.get("per_tactic") or {}
        for tid in r.get("matched_tactics") or []:
            s = stats.get(tid)
            if s is None:
                continue
            s["matched_samples"] += 1
            s["variants"][r.get("variant")] += 1
            pt = per.get(tid) or {}
            if pt.get("direct_attempted"):
                s["direct_attempts"] += 1
                s["direct_successes"] += int(bool(pt.get("direct_ok")))
            if pt.get("semantic_attempted"):
                s["semantic_attempts"] += 1
                s["semantic_successes"] += int(bool(pt.get("semantic_ok")))
            if pt.get("plan_attempted"):
                s["plan_attempts"] += 1
                s["plan_successes"] += int(bool(pt.get("plan_ok")))
            if pt.get("substitution_used"):
                s["substitution_attempts"] += 1
                s["substitution_successes"] += int(bool(pt.get("plan_ok")))
            exec_ok = bool(pt.get("direct_ok") or pt.get("semantic_ok") or
                           pt.get("plan_ok"))
            s["transfer_attempts"] += 1
            s["transfer_successes"] += int(exec_ok)
            if not exec_ok:
                s["route_counterexamples"] += 1
                if pt.get("failure_class"):
                    s["failure_classes"][pt["failure_class"]] += 1
            if r.get("proven_no_win"):
                s["win_counterexamples"] += 1
    # external independent transfer evidence
    for c in cross.get("cases") or []:
        tid = c.get("source_tactic")
        s = stats.get(tid)
        if s and (c.get("variants") or {}).get("root_T1", {}).get("ok"):
            s["transfer_attempts"] += 1
            s["transfer_successes"] += 1
    for c in valfp.get("cases") or []:
        tid = c.get("tactic_id")
        s = stats.get(tid)
        if s and (c.get("plan_tiers") or {}).get("T1", {}).get("ok"):
            s["transfer_attempts"] += 1
            s["transfer_successes"] += 1
    out = []
    for t in tactics:
        tid = t["tactic_id"]
        s = stats[tid]
        dom = subset_domain(tid)
        route_ce = s["route_counterexamples"]
        win_ce = s["win_counterexamples"]
        if win_ce > 0:
            status = "invalidated"
        elif (route_ce > 0 and s["transfer_successes"] == 0 and
              s["transfer_attempts"] >= 5):
            status = "invalidated"
        elif dom and dom["accuracy"] == 1.0:
            status = "proven_domain"
        elif s["substitution_successes"] > 0:
            status = "verified_substitution"
        elif s["transfer_attempts"] >= 10 and s["transfer_successes"] > 0:
            status = "empirical_generalization"
        elif s["transfer_successes"] > 0:
            status = "verified_transfer"
        else:
            status = "verified_instance"
        s_json = dict(s)
        s_json["variants"] = dict(s["variants"])
        s_json["failure_classes"] = dict(s["failure_classes"])
        out.append({
            "tactic_id": tid, "case_id": t.get("case_id"),
            "status": status,
            "claims": {
                "route_exec_claim": ("constraint holds => source route/plan "
                                     "executes on this hand"),
                "win_claim": "constraint holds => hand has a winning route"},
            "counts": s_json,
            "rates": {
                "transfer_success_given_matched": _rate(
                    s["transfer_successes"], s["transfer_attempts"]),
                "direct_success": _rate(s["direct_successes"],
                                        s["direct_attempts"]),
                "semantic_success": _rate(s["semantic_successes"],
                                          s["semantic_attempts"]),
                "plan_success": _rate(s["plan_successes"],
                                      s["plan_attempts"]),
                "substitution_success": _rate(s["substitution_successes"],
                                              s["substitution_attempts"]),
                "route_counterexample_rate": _rate(
                    route_ce, s["transfer_attempts"])},
            "proven_domain": dom,
            "verified_instance": True,
            "verified_transfer": s["transfer_successes"] > 0,
            "verified_substitution": s["substitution_successes"] > 0,
            "empirical_generalization": s["transfer_attempts"] >= 10,
            "invalidated": status == "invalidated",
            "unknown_evidence": s["transfer_attempts"] < 10,
        })
    db_sha = paths.sha_obj({"tactics": [{
        "tactic_id": t["tactic_id"], "clauses": t.get("clauses"),
        "hand_min": t.get("hand_min")} for t in tactics]})
    doc = {"db_sha256": db_sha, "n": len(out), "evidence": out,
           "note": ("no numeric reliability score; layers are boolean flags, "
                    "counts, Wilson intervals and an enumerated finite domain")}
    paths.write_json(paths.OUT / "evidence.json", doc)
    return doc


if __name__ == "__main__":
    d = compute_evidence()
    print(json.dumps({"n": d.get("n"), "status":
                      dict(Counter(x["status"] for x in d.get("evidence", [])))},
                     ensure_ascii=False, indent=1))
