"""Distinct probability quantities and a brute-force toy truth check."""
import itertools
import math
from collections import Counter

from ..r19 import coverage as CV
from ..r19 import coverage_match as CM


def p_static(tactics, deck_counts, extra_counts=None, include_random=False,
             hand_size=6):
    r = CV.CoverageEngine(tactics, hand_size=hand_size,
                          include_random=include_random).evaluate(
        deck_counts, extra_counts=extra_counts)
    return r


def select_verified(tactics, evidence_doc, allowed=(
        "verified_transfer", "verified_substitution",
        "empirical_generalization", "proven_domain")):
    ev = {e["tactic_id"]: e for e in evidence_doc.get("evidence") or []}
    out = []
    for t in tactics:
        e = ev.get(t.get("tactic_id"))
        if e and not e.get("invalidated") and e.get("status") in allowed:
            out.append(t)
    return out


def p_verified(tactics, evidence_doc, deck_counts, extra_counts=None):
    sel = select_verified(tactics, evidence_doc)
    r = p_static(sel, deck_counts, extra_counts) if sel else {
        "numerator": 0, "denominator": math.comb(sum(deck_counts.values()), 6),
        "probability": 0.0, "percent": 0.0}
    r = dict(r)
    r["verified_tactics"] = [t.get("tactic_id") for t in sel]
    r["definition"] = ("exact static coverage of tactics that have at least "
                       "verified_transfer evidence and no invalidating "
                       "counterexample; still a static condition model")
    return r


def empirical_summary(records):
    n = len(records)
    def rate(key_fn, pred=None):
        k = sum(1 for r in records if (pred(r) if pred else key_fn(r)))
        return {"k": k, "n": n, "rate": round(k / n, 6) if n else None}
    from .paths import wilson
    out = {}
    for name, fn in (
            ("p_static_match", lambda r: bool(r.get("matched"))),
            ("p_found_search", lambda r: bool(r.get("win_confirmed"))),
            ("p_policy_plan", lambda r: bool(
                (r.get("plan_guided") or {}).get("win") or
                (r.get("local_replan") or {}).get("win"))),
            ("p_verified_execution", lambda r: bool(
                (r.get("direct") or {}).get("ok") or
                (r.get("semantic") or {}).get("ok"))),
            ("unresolved", lambda r: not bool(
                r.get("win_confirmed") or r.get("proven_no_win"))),
            ("proven_no_win", lambda r: bool(r.get("proven_no_win")))):
        k = sum(1 for r in records if fn(r))
        out[name] = {"k": k, "n": n,
                     "rate": round(k / n, 6) if n else None,
                     "ci95": wilson(k, n) if n else None}
    return out


def simulate_ordered_policy(per_hand, order):
    """per_hand: list of {tactic_id: bool}. Try tactics in order until success."""
    wins, attempts = 0, 0
    for outcomes in per_hand:
        tried = 0
        ok = False
        for tid in order:
            if tid in outcomes:
                tried += 1
                if outcomes[tid]:
                    ok = True
                    break
        wins += int(ok)
        attempts += tried
    n = len(per_hand)
    return {"n": n, "wins": wins,
            "rate": round(wins / n, 6) if n else None,
            "mean_attempts": round(attempts / n, 4) if n else None,
            "order": list(order)}


def toy_validation():
    """Exhaustive truth check of set algebra and non-comparability."""
    codes = list(range(1, 9))
    deck = Counter({c: 1 for c in codes})
    denom = math.comb(8, 2)
    hands = [Counter(h) for h in itertools.combinations(codes, 2)]
    t1 = {"tactic_id": "T1", "clauses": [{"hand_min": {1: 1}}]}
    t2 = {"tactic_id": "T2", "clauses": [
        {"hand_roles": [{"need": 1, "eligible": [2, 3]}]}]}
    t3 = {"tactic_id": "T3", "clauses": [{"hand_min": {6: 1}}]}
    tactics = [t1, t2, t3]
    exact = p_static(tactics, deck, hand_size=2)["numerator"]
    brute_static = sum(1 for h in hands if any(
        any(CM.hand_clause_ok(dict(cl), h, deck) for cl in t["clauses"])
        for t in tactics))
    # ground truth route execution: T3 has a hidden false-positive condition
    def route_ok(h, tid):
        if tid == "T1":
            return h.get(1, 0) > 0
        if tid == "T2":
            return h.get(2, 0) > 0 or h.get(3, 0) > 0
        if tid == "T3":
            return h.get(6, 0) > 0 and h.get(7, 0) == 0
        return False
    hidden_route = lambda h: h.get(8, 0) > 0 and h.get(5, 0) > 0
    exists = [any(route_ok(h, t["tactic_id"]) for t in tactics) or hidden_route(h)
              for h in hands]
    static_pred = [any(any(CM.hand_clause_ok(dict(cl), h, deck)
                           for cl in t["clauses"])
                       for t in tactics) for h in hands]
    p_static_val = exact / denom
    p_exists = sum(exists) / denom
    per_hand = [{t["tactic_id"]: route_ok(h, t["tactic_id"]) for t in tactics}
                for h in hands]
    pol = simulate_ordered_policy(per_hand, ["T1", "T2", "T3"])
    # hidden-route-only deck: static misses a real route
    t_hidden = {"tactic_id": "TH", "clauses": [{"hand_min": {8: 1, 5: 1}}]}
    static_hidden = p_static([t_hidden], deck, hand_size=2)["numerator"] / denom
    return {
        "n_hands": len(hands), "denominator": denom,
        "exact_union_numerator": exact, "brute_force_union": brute_static,
        "union_equals_bruteforce": exact == brute_static,
        "p_static": round(p_static_val, 6),
        "p_exists_gt_static": p_exists > p_static_val,
        "p_exists": round(p_exists, 6),
        "static_false_positive_hands": sum(
            1 for h, sp, ex in zip(hands, static_pred, exists) if sp and not ex),
        "static_false_negative_hands": sum(
            1 for h, sp, ex in zip(hands, static_pred, exists) if ex and not sp),
        "hidden_route_static": round(static_hidden, 6),
        "p_policy_ordered": pol,
        "policy_differs_from_static": pol["rate"] != round(p_static_val, 6),
        "note": ("P_static can be above and below P_exists depending on false "
                 "positives/misses; no general bound; overlapping tactics must "
                 "use union, not sum"),
    }
