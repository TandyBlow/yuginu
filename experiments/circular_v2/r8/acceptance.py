"""Post-freeze acceptance loader; never imported by independent search."""
import json
from pathlib import Path

from .core import HERE, V2_DIR, read_json, snapshot_summary
from .executor import PlanExecutor
from .goalcheck import goal_holds, normalize_goal
from .planner import plan_search
from .provenance import verify

R6_DIR = V2_DIR / "r6_acceptance"


def load_cases(root=None):
    p = Path(root or R6_DIR) / "cases.json"
    return json.loads(p.read_text(encoding="utf-8"))


def load_r7_replay(root=None):
    p = Path(root or R6_DIR) / "r7_lucina_replay.json"
    return json.loads(p.read_text(encoding="utf-8"))


def case_condition_check(condition, snap, self_player=0):
    s = snapshot_summary(snap, self_player)
    missing = []
    req = normalize_goal(condition or {})
    for loc in ("field", "faceup_szone", "set_szone", "hand"):
        for code in req[loc]:
            pool = {
                "field": s["field_codes"],
                "faceup_szone": s["faceup_szone"],
                "set_szone": s["set_szone"],
                "hand": s["hand_codes"],
            }[loc]
            if int(code) not in pool:
                missing.append([loc, int(code)])
    for key, field in (("hand_contains", "hand_codes"),
                       ("field_contains", "field_codes"),
                       ("faceup_backrow", "faceup_szone")):
        for code in (condition or {}).get(key, ()):
            if int(code) not in s[field]:
                missing.append([key, int(code)])
    if (condition or {}).get("normal_used") is not None:
        if bool(s["normal_used"]) != bool(condition["normal_used"]):
            missing.append(["normal_used", bool(condition["normal_used"])])
    for code in (condition or {}).get("overlays_contains", ()):
        if int(code) not in set(s.get("overlays") or ()):
            missing.append(["overlays_contains", int(code)])
    return {"satisfied": not missing, "missing": missing}


def evaluate_snapshot(goal, snap, self_player=0):
    return {"goal_holds": goal_holds(snap, goal, self_player),
            "condition": case_condition_check(goal, snap, self_player)}


def targeted_solve(spec, goal, source, facts, algorithm="greedy",
                   heuristic="goal_count", max_expansions=2500,
                   time_limit=20.0, script_source="lua"):
    plan_res = plan_search(spec, goal, source=source, facts=facts,
                           algorithm=algorithm, heuristic=heuristic,
                           max_expansions=max_expansions,
                           time_limit=time_limit)
    exec_res = None
    if plan_res.get("solved"):
        ex = PlanExecutor(spec, plan_res["plan"], goal, facts,
                          corpus=source.corpus, script_source=script_source)
        exec_res = ex.run()
    snap = None
    if exec_res is not None and exec_res.get("solved"):
        snap = ex.goal_snapshot
    return {
        "solved_abstract": bool(plan_res.get("solved")),
        "plan_stats": plan_res.get("stats"),
        "plan": plan_res.get("plan") or [],
        "engine_verified": bool(exec_res and exec_res.get("solved")),
        "exec": ({k: exec_res.get(k) for k in (
            "solved", "steps_done", "plan_length", "failure",
            "goal_missing", "final", "prompts")} if exec_res else None),
        "snapshot_check": (case_condition_check(goal, snap)
                           if snap is not None else None),
        "snapshot": snap,
    }


def verify_before_targeted(manifest_path):
    return verify(manifest_path)
