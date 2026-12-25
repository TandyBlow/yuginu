"""Aggregation helpers for the R24 corrected layers."""
from experiments.circular_v2.r24.probability_base import wilson_ci


def _rate(rows, key):
    n = len(rows)
    k = sum(1 for r in rows if r.get(key))
    return round(k / n, 4) if n else 0.0, wilson_ci(k, n) if n else [0, 0]


def aggregate(rows):
    n = len(rows)
    if not n:
        return {"n": 0}
    out = {"n": n}
    for key in ("legal_action", "effect_activation", "resource_conversion",
                "follow_up", "concrete_terminal_capability",
                "hand_interference", "direct_win", "search_incomplete",
                "known_route_complete", "old_effective", "old_terminal"):
        p, ci = _rate(rows, key)
        out["p_" + key] = p
        out["ci_" + key] = ci
    k_old_no = sum(1 for r in rows
                   if r.get("old_effective")
                   and not r.get("concrete_terminal_capability"))
    out["old_effective_without_concrete_terminal"] = k_old_no
    out["p_old_effective_without_concrete_terminal"] = round(k_old_no / n, 4)
    k_term_old_false = sum(1 for r in rows
                           if not r.get("old_effective")
                           and r.get("concrete_terminal_capability"))
    out["new_concrete_without_old_effective"] = k_term_old_false
    out["mean_max_concrete_impedance"] = round(
        sum(r.get("max_concrete_impedance", 0) for r in rows) / n, 3)
    out["mean_max_hand_interference"] = round(
        sum(r.get("max_hand_interference", 0) for r in rows) / n, 3)
    out["mean_max_concrete_any"] = round(
        sum(r.get("max_concrete_any", 0) for r in rows) / n, 3)
    dist = {}
    for r in rows:
        k = str(r.get("max_concrete_impedance", 0))
        dist[k] = dist.get(k, 0) + 1
    out["max_concrete_impedance_distribution"] = dist
    replayed = [r for r in rows if r.get("engine_status") != "not_replayed"]
    out["engine_replayed"] = len(replayed)
    out["engine_confirmed_full_plan"] = sum(
        1 for r in replayed if r.get("engine_confirmed"))
    out["p_engine_full_plan_given_replayed"] = round(
        out["engine_confirmed_full_plan"] / len(replayed), 4) if replayed else None
    out["legal_action_mean"] = round(
        sum(r.get("legal_actions", 0) for r in rows) / n, 2)
    return out
