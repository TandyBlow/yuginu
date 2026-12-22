"""Counterexample-driven constraint repair for abstract plans."""
from .executor import PlanExecutor
from .planner import plan_search


def step_key(step):
    return (
        step.get("op"),
        step.get("actor"),
        step.get("target"),
        step.get("effect_id"),
        tuple(sorted(step.get("materials") or ())),
        step.get("cost"),
    )


class ConstraintSet:
    def __init__(self):
        self.blocked_steps = set()
        self.history = []

    def add_block(self, step, reason):
        key = step_key(step)
        if key not in self.blocked_steps:
            self.blocked_steps.add(key)
            self.history.append({"blocked_step": step, "reason": reason})
            return True
        return False

    def allows(self, step):
        return step_key(step) not in self.blocked_steps

    def to_dict(self):
        return {"history": self.history,
                "blocked_count": len(self.blocked_steps)}


def analyze_failure(exec_res, plan):
    failure = exec_res.get("failure") or {}
    reason = failure.get("reason")
    pos = failure.get("position", 0)
    step = failure.get("expected_step")
    if step is None and plan:
        pos_i = int(pos or 0)
        if reason in ("card_selection_target_unavailable",
                      "select_sum_no_matching_material"):
            pos_i = max(0, pos_i - 1)
        idx = min(max(0, pos_i), len(plan) - 1)
        step = plan[idx]
    category = {
        "no_matching_action_at_step": "action_not_available_at_engine",
        "card_selection_target_unavailable": "selected_card_not_offered",
        "select_sum_no_matching_material": "material_selection_rejected",
        "place_zone_unavailable": "zone_unavailable",
        "position_unavailable": "position_unavailable",
        "chain_required_unmatched": "chain_unmatched",
        "auto_action_mismatch": "auto_action_mismatch",
        "plan_exhausted_goal_missing": "plan_exhausted_goal_missing",
    }.get(reason, reason or "unknown_failure")
    return {
        "category": category,
        "original_reason": reason,
        "position": pos,
        "prompt": failure.get("prompt"),
        "step": step,
        "available": failure.get("available") or [],
    }


def plan_with_repair(spec, goal, source, facts, algorithm="greedy",
                     heuristic="goal_count", max_expansions=1200,
                     time_limit=20.0, max_repairs=3, corpus=None,
                     script_source="lua", executor_kwargs=None):
    constraints = ConstraintSet()
    attempts = []
    plan_res = None
    exec_res = None
    for attempt in range(max_repairs + 1):
        plan_res = plan_search(
            spec, goal, source=source, facts=facts, algorithm=algorithm,
            heuristic=heuristic, max_expansions=max_expansions,
            time_limit=time_limit, constraints=constraints)
        if not plan_res.get("solved"):
            attempts.append({"attempt": attempt, "plan": plan_res["stats"],
                             "planned": False})
            return {"solved": False, "plan_res": plan_res,
                    "exec_res": exec_res, "attempts": attempts,
                    "constraints": constraints.history}
        ex = PlanExecutor(spec, plan_res["plan"], goal, facts, corpus=corpus,
                          script_source=script_source,
                          **(executor_kwargs or {}))
        exec_res = ex.run()
        attempts.append({
            "attempt": attempt, "planned": True, "plan_length": len(plan_res["plan"]),
            "plan_expansions": plan_res["stats"].get("expansions"),
            "exec_solved": exec_res.get("solved"),
            "steps_done": exec_res.get("steps_done"),
            "failure": exec_res.get("failure"),
        })
        if exec_res.get("solved"):
            return {"solved": True, "plan_res": plan_res, "exec_res": exec_res,
                    "attempts": attempts, "constraints": constraints.history,
                    "repairs": attempt}
        diag = analyze_failure(exec_res, plan_res["plan"])
        if diag.get("step") is None or attempt >= max_repairs:
            attempts[-1]["diagnosis"] = diag
            return {"solved": False, "plan_res": plan_res, "exec_res": exec_res,
                    "attempts": attempts, "constraints": constraints.history,
                    "repairs": attempt, "diagnosis": diag}
        added = constraints.add_block(diag["step"], diag["category"])
        attempts[-1]["diagnosis"] = diag
        attempts[-1]["constraint_added"] = added
        if not added:
            return {"solved": False, "plan_res": plan_res, "exec_res": exec_res,
                    "attempts": attempts, "constraints": constraints.history,
                    "repairs": attempt, "diagnosis": diag}
    return {"solved": False, "plan_res": plan_res, "exec_res": exec_res,
            "attempts": attempts, "constraints": constraints.history,
            "repairs": max_repairs}
