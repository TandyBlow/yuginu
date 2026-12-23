"""Math-vs-engine validation: fixed-route replay plus re-planning."""
import copy
import json
import time
from collections import Counter

from ..r8 import core
from ..r8.executor import PlanExecutor
from ..r8.goalcheck import normalize_goal
from . import patches, probability, solver, specs

FULL_GOAL = {"field": [84815190, 50954680],
             "faceup_szone": [24092792, 64491754],
             "hand": [56651978], "normal_used": True}


def load_tactics(matrix_path=None):
    matrix_path = matrix_path or (
        core.R8_DIR.parent / "r9_results" / "r9_starters" / "matrix.json")
    data = json.loads(open(matrix_path, encoding="utf-8").read())
    out = {}
    for row in data.get("rows", ()) + data.get("natural_rows", ()):
        tac = row.get("tactic") or {}
        if tac.get("tactic_id"):
            out[tac["tactic_id"]] = tac
    return out


def generic_assignment(route, hand):
    """Pick distinct hand copies for route generic cost conditions."""
    hmin = probability.route_hand_min(route)
    avail = Counter({int(k): int(v) for k, v in dict(hand).items()})
    for c, n in hmin.items():
        if avail.get(c, 0) < n:
            return None
        avail[c] -= n
    conds = list(probability.route_generic(route))
    conds.sort(key=lambda g: len(g.get("eligible", ())))
    chosen = []

    def rec(i):
        if i == len(conds):
            return True
        for code in conds[i].get("eligible", ()):
            code = int(code)
            if avail.get(code, 0) <= 0:
                continue
            avail[code] -= 1
            chosen.append((int(conds[i].get("step", -1)), code))
            if rec(i + 1):
                return True
            chosen.pop()
            avail[code] += 1
        return False

    return chosen if rec(0) else None


def instantiate_plan(tactic, assignment):
    plan = copy.deepcopy(tactic.get("symbolic_actions") or [])
    for step_i, code in assignment or ():
        if 0 <= step_i < len(plan):
            plan[step_i]["cost"] = int(code)
    return plan


def replay_route(route, tactic, spec, facts, goal):
    hand = Counter(int(x) for x in spec.get("hand", ()))
    assignment = generic_assignment(route, hand)
    if assignment is None:
        return {"route_id": route.get("route_id"), "status": "assignment_failed",
                "failure": {"reason": "no_generic_assignment"}}
    plan = instantiate_plan(tactic, assignment)
    t0 = time.perf_counter()
    ex = PlanExecutor(spec, plan, normalize_goal(goal), facts,
                      corpus=None, script_source="lua")
    out = ex.run()
    return {
        "route_id": route.get("route_id"),
        "assignment": assignment,
        "status": "engine_verified" if out.get("solved") else "replay_failed",
        "steps_done": out.get("steps_done"),
        "plan_length": out.get("plan_length"),
        "failure": out.get("failure"),
        "goal_missing": out.get("goal_missing"),
        "elapsed_sec": round(time.perf_counter() - t0, 4),
    }


def replan_from_goal(spec, goal, source, facts, algorithm, heuristic,
                     max_expansions=1200, time_limit=6.0):
    row = solver.solve_goal(
        spec, goal, source, facts, declared_hand=list(spec.get("hand", ())),
        algorithm=algorithm, heuristic=heuristic,
        max_expansions=max_expansions, time_limit=time_limit)
    return {
        "algorithm": algorithm, "heuristic": heuristic,
        "status": row["status"], "steps_done": (row.get("exec") or {}).get("steps_done"),
        "failure": (row.get("exec") or {}).get("failure"),
        "goal_missing": row.get("goal_missing"),
        "plan": row.get("plan", {}).get("steps"),
        "execution": row.get("exec"),
    }


def classify(math_any, fixed_verified, replan_verified, replan_attempted,
             budget_limited):
    if math_any and (fixed_verified or replan_verified):
        return "true_positive"
    if math_any and not fixed_verified and not replan_verified:
        return "math_positive_engine_unknown"
    if not math_any and (fixed_verified or replan_verified):
        return "math_negative_engine_true"
    return "unknown_budget" if budget_limited else "math_negative_engine_unknown"


def evaluate_opening(spec, goal, routes_by_goal, tactics_by_id, source, facts,
                     goal_name="full", max_routes=8, max_expansions=1200,
                     time_limit=6.0):
    patches.apply()
    if source is not None and facts:
        patches.enrich_facts(source, facts)
    hand = Counter(int(x) for x in spec.get("hand", ()))
    remaining = Counter(int(x) for x in spec.get("deck", ()))
    deck = Counter(hand) + Counter(remaining)
    routes = routes_by_goal.get(goal_name, ())
    feasible = [r for r in routes
                if probability.route_feasible(r, hand, deck)]
    attempts = []
    fixed_verified = False
    for r in feasible[:max_routes]:
        tac = tactics_by_id.get(r.get("route_id"))
        if not tac:
            continue
        res = replay_route(r, tac, spec, facts, goal)
        attempts.append(res)
        if res.get("status") == "engine_verified":
            fixed_verified = True
            break
    replan = None
    replan_verified = False
    if not fixed_verified:
        replan = replan_from_goal(spec, goal, source, facts, "greedy",
                                  "goal_count", max_expansions, time_limit)
        replan_verified = replan["status"] == "engine_verified"
        if not replan_verified and math_feasible_route_count(feasible) > 0:
            alt = replan_from_goal(spec, goal, source, facts, "astar",
                                   "h_add", max_expansions, time_limit)
            replan["alt"] = alt
            replan_verified = alt["status"] == "engine_verified"
    budget_limited = bool(replan and replan["status"] in
                          ("budget_exhausted", "abstract_model_not_found"))
    outcome = classify(bool(feasible), fixed_verified, replan_verified,
                       replan is not None, budget_limited)
    return {
        "seed": spec.get("seed"), "hand": sorted(int(x) for x in spec.get("hand", ())),
        "math_any": bool(feasible),
        "math_feasible_routes": [r.get("route_id") for r in feasible],
        "fixed_attempts": attempts,
        "fixed_verified": fixed_verified,
        "fixed_route_replay_verified": fixed_verified,
        "replan": replan,
        "replan_verified": replan_verified,
        "alternative_found_by_replan": bool(feasible and not fixed_verified and
                                             replan_verified),
        "outcome": outcome,
        "goal_name": goal_name,
    }


def math_feasible_route_count(feasible):
    return len(feasible)


def summarize(records):
    counts = Counter(r["outcome"] for r in records)
    fixed = sum(1 for r in records if r["fixed_verified"])
    replan_only = sum(1 for r in records
                      if not r["fixed_verified"] and r["replan_verified"])
    failures = Counter()
    for r in records:
        for a in r.get("fixed_attempts") or ():
            if a.get("status") != "engine_verified":
                failures[(a.get("failure") or {}).get("reason")] += 1
        rep = r.get("replan") or {}
        if rep.get("failure"):
            failures[(rep["failure"] or {}).get("reason")] += 1
    return {"n": len(records), "outcomes": dict(counts),
            "fixed_route_verified": fixed, "replan_only_verified": replan_only,
            "failure_reasons": {str(k): v for k, v in failures.items()},
            "records": records}
