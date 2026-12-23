"""Evaluation and statistics helpers for R11 main x extra cross contrast."""
import json
import math
import time
from collections import Counter
from pathlib import Path

from ..r10 import (goal_model, loader, routes as R, semantics_r10,
                   verify_summary as VS)
from ..r8 import core
from ..r8.executor import PlanExecutor
from ..r8.goalcheck import normalize_goal
from ..r8.semantics import SemanticSource
from ..r9 import probability, solver, specs, validation
from . import common

GOAL_NAMES = ("full", "full_normal", "pair", "hana", "crystal", "user_end")
CONFIG = {"max_routes": 8, "max_expansions": 1000, "time_limit": 5.0,
          "algorithm": "greedy", "heuristic": "goal_count",
          "script_source": "lua", "semantics": "r10"}


def _replay(spec, route, tactic, facts, goal):
    hand = Counter(int(x) for x in spec.get("hand", ()))
    assignment = validation.generic_assignment(route, hand)
    if assignment is None:
        return {"status": "assignment_failed", "failure": {"reason": "no_generic_assignment"}}
    plan = validation.instantiate_plan(tactic, assignment)
    ex = PlanExecutor(spec, plan, normalize_goal(goal), facts,
                      corpus=None, script_source="lua")
    out = ex.run()
    return {"status": "engine_verified" if out.get("solved") else "replay_failed",
            "failure": out.get("failure") if not out.get("solved") else None,
            "final_summary": out.get("final") if out.get("solved") else None,
            "steps_done": out.get("steps_done"), "plan_length": out.get("plan_length")}


def _eval_opening(spec, goals, routes_by_goal, tactics, src, facts, full_goal):
    feasible = [r for r in routes_by_goal.get("full", ())
                if probability.route_feasible(
                    r, Counter(int(x) for x in spec["hand"]),
                    Counter(int(x) for x in spec["hand"]) +
                    Counter(int(x) for x in spec["deck"]))]
    fixed_verified, fixed_final, attempts = False, None, []
    for r in feasible[:CONFIG["max_routes"]]:
        tac = tactics.get(r.get("tactic_id")) or r.get("tactic")
        if not tac:
            continue
        res = _replay(spec, r, tac, facts, full_goal)
        attempts.append({"route_id": r.get("route_id"), "status": res["status"],
                         "failure": res.get("failure")})
        if res["status"] == "engine_verified":
            fixed_verified, fixed_final = True, res.get("final_summary")
            break
    replan, replan_verified, replan_final = None, False, None
    if not fixed_verified:
        row = solver.solve_goal(
            spec, full_goal, src, facts, declared_hand=spec["hand"],
            algorithm="greedy", heuristic="goal_count",
            max_expansions=CONFIG["max_expansions"],
            time_limit=CONFIG["time_limit"])
        replan = {"status": row["status"], "failure": (row.get("exec") or {}).get("failure")}
        replan_verified = row["status"] == "engine_verified"
        if replan_verified:
            replan_final = row.get("final_summary")
        elif feasible:
            alt = solver.solve_goal(
                spec, full_goal, src, facts, declared_hand=spec["hand"],
                algorithm="astar", heuristic="h_add",
                max_expansions=CONFIG["max_expansions"],
                time_limit=CONFIG["time_limit"])
            replan["alt_status"] = alt["status"]
            if alt["status"] == "engine_verified":
                replan_verified, replan_final = True, alt.get("final_summary")
                replan["status"] = "engine_verified_by_alt"
    verified = fixed_verified or replan_verified
    final = fixed_final or replan_final
    state = goal_model.state_from_final(final) if final else None
    goal_hits = {}
    for gname in GOAL_NAMES:
        if state is not None:
            goal_hits[gname] = goal_model.state_satisfies(state, goals[gname])
        else:
            goal_hits[gname] = False
    outcome = validation.classify(
        bool(feasible), fixed_verified, replan_verified, replan is not None,
        bool(replan and replan.get("status") in
             ("budget_exhausted", "abstract_model_not_found")))
    return {
        "math_any": bool(feasible),
        "math_routes": [r.get("route_id") for r in feasible],
        "fixed_verified": fixed_verified,
        "replan_verified": replan_verified and not fixed_verified,
        "verified": verified,
        "outcome": outcome,
        "replan_status": (replan or {}).get("status"),
        "goal_hits": goal_hits,
        "normal_used": None if final is None else final.get("normal_used"),
        "hand_count": None if final is None else len(final.get("hand") or ()),
        "final_summary": final,
        "hand": sorted(int(x) for x in spec["hand"]),
        "attempts": attempts,
    }


def _summarize(recs, decks):
    summary = {}
    for name in decks:
        rs = [r for r in recs if r["deck"] == name]
        n = len(rs)
        if not n:
            continue
        verified = [r for r in rs if r["verified"]]
        summary[name] = {
            "n": n,
            "math_full_rate": round(sum(r["math_any"] for r in rs) / n, 6),
            "fixed_route_verified_rate": round(
                sum(r["fixed_verified"] for r in rs) / n, 6),
            "replan_only_rate": round(
                sum(r["replan_verified"] for r in rs) / n, 6),
            "engine_verified_rate": round(len(verified) / n, 6),
            "engine_verified_ci95": VS.wilson(len(verified), n),
            "unknown_rate": round(sum(
                1 for r in rs if r["outcome"] in
                ("unknown_budget", "math_positive_engine_unknown")) / n, 6),
            "math_positive_unknown_rate": round(sum(
                1 for r in rs if r["math_any"] and not r["verified"]) / n, 6),
            "outcomes": dict(Counter(r["outcome"] for r in rs)),
            "per_goal_engine_rate": {
                g: round(sum(r["goal_hits"][g] for r in rs) / n, 6)
                for g in GOAL_NAMES},
            "normal_retained_rate_verified": round(
                sum(1 for r in verified if r["normal_used"] is False) /
                len(verified), 6) if verified else None,
            "full_normal_rate_verified": round(
                sum(1 for r in verified if r["goal_hits"]["full_normal"]) /
                len(verified), 6) if verified else None,
            "hand_remaining_mean_verified": round(
                sum(r["hand_count"] or 0 for r in verified) /
                len(verified), 4) if verified else None,
        }
    return summary


def _paired(a_recs, b_recs, key):
    da = {r["seed"]: r for r in a_recs}
    db = {r["seed"]: r for r in b_recs}
    diffs = []
    for s in sorted(set(da) & set(db)):
        if key == "verified":
            va = 1.0 if da[s]["verified"] else 0.0
            vb = 1.0 if db[s]["verified"] else 0.0
        else:
            va = 1.0 if da[s]["math_any"] else 0.0
            vb = 1.0 if db[s]["math_any"] else 0.0
        diffs.append(va - vb)
    if not diffs:
        return None
    mean = sum(diffs) / len(diffs)
    var = sum((x - mean) ** 2 for x in diffs) / max(1, len(diffs) - 1)
    se = math.sqrt(var / len(diffs)) if len(diffs) > 1 else 0.0
    return {"n_pairs": len(diffs), "mean_diff": round(mean, 6),
            "ci95": [round(mean - 1.96 * se, 6), round(mean + 1.96 * se, 6)]}


def _deltas(summary, prefix):
    def g(n, m):
        return summary.get(n, {}).get(m)
    out = {}
    metrics = ("math_full_rate", "fixed_route_verified_rate",
               "replan_only_rate", "engine_verified_rate", "unknown_rate")
    for m in metrics:
        a, b, c, d = (g(n, m) for n in ("A", "B", "C", "D"))
        if None in (a, b, c, d):
            continue
        out[m] = {
            "Delta_main_14": round(c - a, 6),
            "Delta_main_15": round(d - b, 6),
            "Delta_extra_human": round(b - a, 6),
            "Delta_extra_program": round(d - c, 6),
            "Interaction": round(d - c - b + a, 6),
            "D_minus_A": round(d - a, 6),
        }
    return out


