"""R20 error taxonomy A-M and metric definitions."""
from collections import Counter

CLASSES = {
    "A": "constraint_holds_route_success",
    "B": "constraint_holds_direct_fail_semantic_success",
    "C": "constraint_holds_local_replan_success",
    "D": "constraint_holds_other_route_win",
    "E": "constraint_holds_confirmed_wrong_condition",
    "F": "constraint_holds_proven_unwinnable",
    "G": "constraint_holds_budget_insufficient",
    "H": "constraint_false_search_win",
    "I": "constraint_false_proven_unwinnable",
    "J": "constraint_false_undetermined",
    "K": "random_or_unknown_info",
    "L": "engine_or_protocol_error",
    "M": "opponent_model_or_premise_mismatch",
}


def _ok(d):
    return bool(d and d.get("win") and d.get("verified_ok", True))


def classify(rec):
    """Primary taxonomy class from one paired audit record."""
    if rec.get("engine_error") or rec.get("protocol_error"):
        return "L"
    matched = bool(rec.get("matched"))
    random_req = bool(rec.get("random_required"))
    direct = rec.get("direct") or {}
    semantic = rec.get("semantic") or {}
    local = rec.get("local_replan") or {}
    plan = rec.get("plan_guided") or {}
    search = rec.get("search") or {}
    hi = rec.get("higher_budget") or {}
    proven_no = (search.get("status") == "PROVEN_NO_LETHAL" or
                 hi.get("status") == "PROVEN_NO_LETHAL" or
                 rec.get("proven_no_win"))
    search_win = _ok(search) or _ok(hi) or _ok(plan) or _ok(local)
    if matched:
        if random_req and not (direct.get("ok") or semantic.get("ok")):
            return "K"
        if direct.get("ok"):
            return "A"
        if semantic.get("ok"):
            return "B"
        if _ok(local):
            return "C"
        if _ok(plan) or _ok(search) or _ok(hi):
            return "D"
        if rec.get("wrong_condition_confirmed"):
            return "E"
        if proven_no:
            return "F"
        if rec.get("premise_mismatch"):
            return "M"
        return "G"
    if search_win:
        return "H"
    if proven_no:
        return "I"
    if random_req:
        return "K"
    return "J"


def outcome_fields(rec):
    matched = bool(rec.get("matched"))
    return {
        "matched": matched,
        "direct_attempted": bool((rec.get("direct") or {}).get("attempted")),
        "direct_ok": bool((rec.get("direct") or {}).get("ok")),
        "semantic_attempted": bool((rec.get("semantic") or {}).get("attempted")),
        "semantic_ok": bool((rec.get("semantic") or {}).get("ok")),
        "local_attempted": bool((rec.get("local_replan") or {}).get("attempted")),
        "local_ok": bool((rec.get("local_replan") or {}).get("win")),
        "plan_attempted": bool((rec.get("plan_guided") or {}).get("attempted")),
        "plan_ok": bool((rec.get("plan_guided") or {}).get("win")),
        "search_ok": bool(_ok(rec.get("search")) or
                          _ok(rec.get("higher_budget"))),
        "higher_ok": bool(_ok(rec.get("higher_budget"))),
        "win": bool(rec.get("win_confirmed")),
        "proven_no_win": bool(rec.get("proven_no_win")),
        "unresolved": not bool(rec.get("win_confirmed") or rec.get("proven_no_win")),
    }


def summarize(records):
    """Aggregate metrics with Wilson 95% intervals."""
    from .paths import wilson
    n = len(records)
    cls = Counter(r.get("taxonomy") for r in records)
    f = [outcome_fields(r) for r in records]
    matched = [x for x in f if x["matched"]]
    unmatched = [x for x in f if not x["matched"]]
    nm = len(matched)
    nu = len(unmatched)
    wins = sum(1 for x in f if x["win"])
    confirmed_wrong = sum(1 for r in records
                          if r.get("wrong_condition_confirmed"))
    h = sum(1 for r in records if r.get("taxonomy") == "H")
    undetermined = sum(1 for x in f if x["unresolved"])

    def rate(k, d):
        return {"n": d, "k": k,
                "rate": round(k / d, 6) if d else None,
                "ci95": wilson(k, d) if d else None}

    return {
        "n": n, "classes": dict(sorted(cls.items())),
        "constraint_hit": rate(sum(1 for x in f if x["matched"]), n),
        "win_confirmed": rate(wins, n),
        "direct_over_matched": rate(sum(1 for x in matched if x["direct_ok"]), nm),
        "semantic_over_matched": rate(
            sum(1 for x in matched if x["semantic_ok"]), nm),
        "local_over_matched": rate(
            sum(1 for x in matched if x["local_ok"]), nm),
        "plan_over_matched": rate(
            sum(1 for x in matched if x["plan_ok"]), nm),
        "search_over_unmatched": rate(
            sum(1 for x in unmatched if x["search_ok"]), nu),
        "confirmed_constraint_error": rate(confirmed_wrong, nm),
        "confirmed_miss": rate(h, nu),
        "undetermined": rate(undetermined, n),
        "proven_no_win": rate(sum(1 for x in f if x["proven_no_win"]), n),
    }


def decompose(records):
    """Disjoint partition of samples for the P_static vs P_found gap."""
    c = Counter()
    for r in records:
        f = outcome_fields(r)
        if f["matched"]:
            if f["direct_ok"]:
                c["A_matched_direct_win"] += 1
            elif f["semantic_ok"]:
                c["B_matched_semantic_win"] += 1
            elif f["local_ok"]:
                c["C_matched_local_win"] += 1
            elif f["plan_ok"] or f["search_ok"] or f["higher_ok"]:
                c["D_matched_other_route_win"] += 1
            elif f["proven_no_win"]:
                c["F_matched_proven_no_win"] += 1
            elif r.get("taxonomy") == "K":
                c["K_matched_random_unknown"] += 1
            elif r.get("taxonomy") == "M":
                c["M_matched_premise_mismatch"] += 1
            else:
                c["G_matched_unresolved"] += 1
        else:
            if f["search_ok"]:
                c["H_unmatched_search_win"] += 1
            elif f["proven_no_win"]:
                c["I_unmatched_proven_no_win"] += 1
            else:
                c["J_unmatched_unresolved"] += 1
    return dict(sorted(c.items()))
