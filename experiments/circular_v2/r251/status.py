"""Layered R25.1 goal/status semantics (M1/M2/M3) and old reached criterion."""

STATUS_KEYS = ("goal_met", "capabilities_identified", "abstract_plan_found",
               "legal_order_found", "engine_verified",
               "response_window_realized", "budget_exhausted",
               "search_complete")

MODE_DEFS = {
    "M1": "specific card or tactic target; goal explicit",
    "M2": "generic capability goal (e.g. one non-targeting removal)",
    "M3": "no specified card, terminal, or count",
}


def reached_old(co_usable, independent_effect_units, target_units=6):
    """Exact R25 mode C criterion (audited bug: min lowers the bar)."""
    return co_usable >= min(target_units, independent_effect_units)


def reached_new(co_usable, independent_effect_units, target_units):
    """R25.1: never lower target; also require enough independent units."""
    return independent_effect_units >= target_units and co_usable >= target_units


def counterexamples():
    cases = [(6, 2, 2), (6, 0, 0), (6, 6, 4), (6, 8, 6)]
    out = []
    for target, co, indep in cases:
        out.append({"target": target, "co_usable": co,
                    "independent_effect_units": indep,
                    "old_reached": reached_old(co, indep, target),
                    "new_reached": reached_new(co, indep, target)})
    return out


def classify_mode(goal=None, mode=None):
    if mode in MODE_DEFS:
        return mode
    if goal is None:
        return "M3"
    if isinstance(goal, dict) and ("card" in goal or "cards" in goal):
        return "M1"
    return "M2"


def status_from_search(res, goal=None, mode=None, engine_verified=False,
                       response_window_realized=False):
    """Build the 8 separate booleans; never collapse M3 into one boolean."""
    mode = classify_mode(goal, mode)
    terminals = res.get("terminals") or []
    caps_identified = any(
        any(v for k, v in (t.get("profile") or {}).items()
            if k not in ("recovery", "lock"))
        for t in terminals)
    plan_found = any((t.get("steps") or []) for t in terminals)
    legal_order = bool(plan_found and res.get("states_explored", 0) > 0)
    if mode == "M3":
        goal_met = None
    else:
        goal_met = bool(res.get("goal_met")) if res.get("goal") else False
    complete = (not res.get("budget_exhausted")
                and res.get("frontier_remaining", 0) == 0)
    return {
        "mode": mode, "mode_def": MODE_DEFS[mode],
        "goal_met": goal_met,
        "capabilities_identified": caps_identified,
        "abstract_plan_found": plan_found,
        "legal_order_found": legal_order,
        "engine_verified": bool(engine_verified),
        "response_window_realized": bool(response_window_realized),
        "budget_exhausted": bool(res.get("budget_exhausted")),
        "search_complete": bool(complete),
        "states_explored": res.get("states_explored"),
        "frontier_remaining": res.get("frontier_remaining"),
        "goal": res.get("goal"),
    }
