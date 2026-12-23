"""P0-F/I: paired counterfactual suppression with budgets and bounds."""
import json
import time
from collections import Counter

from ..r8.goalcheck import goal_holds
from . import common, policies as POL, prefix_runner as PR, snapshot_r11 as S11
from .suppression_core import (GOALS, _FACTS, _extract_extra_usage,
                               _facts_for, _scope_codes, execute,
                               load_records, opp_spec_from_record,
                               solve_opponent)

def evaluate_sample(rec, goal_name, src, facts_src=None, opp_deck_name=None,
                    budgets=(0, 1, 2, 3), policies_extra=False):
    goal = GOALS[goal_name]
    live, opp = opp_spec_from_record(rec, opp_deck_name=opp_deck_name)
    facts = _facts_for(src, _scope_codes(live, opp))
    prefix_actions = rec["actions"]
    if opp_deck_name and opp_deck_name != (rec.get("opponent_meta") or {}).get("opp_deck"):
        rebuilt = PR.build_opening_turn(
            live, rec["plan_steps"], rec["generated_from"]["goal"], facts,
            corpus=src.corpus, script_source="lua")
        prefix_actions = rebuilt["actions"]
    t0 = time.perf_counter()
    a_plan = solve_opponent(opp, goal, src, facts)
    out = {
        "endboard_id": rec.get("id"), "goal_name": goal_name,
        "opp_deck": opp_deck_name or (rec.get("opponent_meta") or {}).get("opp_deck"),
        "opp_hand": list(live["opp_hand"]),
        "a_status": a_plan["status"], "a_verified": a_plan["verified"],
        "a_plan_steps": a_plan["plan"] if a_plan["verified"] else [],
        "a_plan_stats": a_plan["stats"],
        "budgets": {}, "elapsed_solve_sec": round(time.perf_counter() - t0, 3),
    }
    if not a_plan["verified"]:
        out["outcome_class"] = ("search_incomplete" if a_plan["status"] in
                                ("budget_exhausted", "abstract_only")
                                else "semantic_or_model_failure")
        return out
    plan = a_plan["plan"]
    # A: same live spec, empty-field prefix built by passing our turn
    empty = PR.build_opening_turn(live, [], {"field": [0]}, facts,
                                  corpus=src.corpus, script_source="lua")
    a_exec = execute(live, empty["actions"], plan, goal, facts, src,
                     active_player=1, policy=None)
    out["empty_prefix_len"] = len(empty["actions"])
    out["a_exec_solved"] = a_exec["solved"]
    a_state = a_exec.get("final_state")
    # B/C/D: real endboard prefix with policies
    alt_plans = []
    branch_states = {}
    for budget in budgets:
        pol = POL.ResponsePolicy(mode="first_legal" if budget else "decline",
                                 budget=budget)
        br = execute(live, prefix_actions, plan, goal, facts, src,
                     active_player=1, policy=pol)
        used_alt = None
        outcome = ("verified" if br["solved"] else
                   "interrupted_with_interference" if pol.used > 0 and
                   br.get("failure") else
                   "interrupted_by_board" if br.get("failure") else
                   "plan_executed_goal_missing")
        if not br["solved"]:
            # bounded replan pool: alternative verified abstract plans
            if not alt_plans:
                for alg, heu in (("astar", "h_add"), ("greedy", "h_add")):
                    alt = solve_opponent(opp, goal, src, facts,
                                         algorithm=alg, heuristic=heu,
                                         max_exp=1000, time_limit=5.0)
                    if alt["verified"] and alt["plan"] != plan:
                        alt_plans.append({"plan": alt["plan"],
                                          "algorithm": alg, "heuristic": heu})
            for ai, alt in enumerate(alt_plans):
                if alt["plan"] == plan:
                    continue
                pol2 = POL.ResponsePolicy(
                    mode="first_legal" if budget else "decline", budget=budget)
                br2 = execute(live, prefix_actions, alt["plan"], goal, facts,
                              src, active_player=1, policy=pol2)
                if br2["solved"]:
                    outcome = "replanned_success"
                    used_alt = ai
                    br = br2
                    pol = pol2
                    break
        state = br.get("final_state")
        branch_states[budget] = state
        diff = S11.diff_state(a_state, state)
        out["budgets"][str(budget)] = {
            "policy": pol.mode, "policy_budget": budget,
            "solved": br["solved"], "outcome": outcome,
            "replanned_success": outcome == "replanned_success",
            "alt_index": used_alt, "policy_used": pol.used,
            "policy_log": pol.log, "failure": br.get("failure"),
            "steps_done": br.get("steps_done"),
            "opp_extra_used": _extract_extra_usage(state, live["opp_extra"]),
            "opp_hand_count": len(((state or {}).get("zones") or {})
                                  .get("1", {}).get("hand", ())),
            "opp_field": [int(c["code"]) for c in
                          (((state or {}).get("zones") or {}).get("1", {})
                           .get("mzone", ()))],
            "diff_vs_A": diff,
        }
    if policies_extra:
        # public-info wait policy and perfect-info stress on single interference
        for pname, pol in (
                ("wait_open_board", POL.ResponsePolicy(
                    mode="first_legal", budget=1,
                    action_keywords=("field",))),
                ("perfect_info", POL.PerfectInfoPolicy(
                    target_codes=[84815190], budget=1))):
            br = execute(live, prefix_actions, plan, goal, facts, src,
                         active_player=1, policy=pol)
            out.setdefault("extra_policies", {})[pname] = {
                "solved": br["solved"], "policy_used": pol.used,
                "log": pol.log, "failure": br.get("failure"),
                "outcome": ("verified" if br["solved"] else
                            ("interrupted_with_interference"
                             if pol.used > 0 and br.get("failure") else
                             "interrupted_by_board" if br.get("failure")
                             else "goal_missing")),
            }
    out["elapsed_total_sec"] = round(time.perf_counter() - t0, 3)
    return out


def summarize(rows):
    n = len(rows)
    a_v = sum(1 for r in rows if r.get("a_verified"))
    a_u = sum(1 for r in rows if not r.get("a_verified") and
              r.get("outcome_class") == "search_incomplete")
    out = {"n": n, "a_verified": a_v, "a_unknown": a_u,
           "a_true_negative": n - a_v - a_u,
           "a_lower": round(a_v / n, 6) if n else None,
           "a_upper": round((a_v + a_u) / n, 6) if n else None,
           "budgets": {}}
    for key in sorted({k for r in rows for k in (r.get("budgets") or {})},
                      key=int):
        vals = [r["budgets"][key] for r in rows
                if key in (r.get("budgets") or {})]
        m = len(vals)
        solved = sum(1 for v in vals if v["solved"])
        out["budgets"][key] = {
            "n_replayable": m,
            "success": solved, "rate": round(solved / m, 6) if m else None,
            "lower_over_all": round(solved / n, 6) if n else None,
            "upper_over_all": round((solved + a_u) / n, 6) if n else None,
            "outcomes": dict(Counter(v["outcome"] for v in vals)),
            "replanned": sum(1 for v in vals if v["replanned_success"]),
            "total_interference_used": sum(v["policy_used"] for v in vals),
            "mean_policy_used": round(sum(v["policy_used"] for v in vals) / m,
                                      4) if m else None,
        }
    # paired suppression vs A (lower/upper bounds)
    for key, b in out["budgets"].items():
        b["suppression_point"] = round(
            (out["a_lower"] or 0) - (b["rate"] or 0), 6)
        b["suppression_lower"] = round(
            (out["a_lower"] or 0) - (b["upper_over_all"] or 0), 6)
        b["suppression_upper"] = round(
            (out["a_upper"] or 0) - (b["lower_over_all"] or 0), 6)
    return out
