"""Performance and budget matrix for planner and engine stages."""
import json
import time

from . import core
from .executor import PlanExecutor
from .goalcheck import normalize_goal
from .planner import plan_search
from .semantics import SemanticSource
from .state import init_state
from .actions import generate_ops
from .targets import enumerate_targets, extra_counter

CASES = [
    ("elf_pair", core.ELF_CAND, 13597785, {"field": [84815190, 50954680]}),
    ("elf_87188910", core.ELF_CAND, 13597785, {"field": [87188910]}),
    ("math_88021907", core.MATH_CAND, 36521307, {"field": [88021907]}),
]


def run_perf(out_sub="r8_performance"):
    out = {"schema": "r8_performance_v1", "abstract_budgets": [1000, 5000, 30000],
           "wall_limits": [1.0, 10.0, 30.0, 60.0],
           "engine_node_budgets": [100, 300, 1000], "cases": []}
    for name, deck, starter, raw_goal in CASES:
        spec = core.starter_spec(deck, starter)
        goal = normalize_goal(raw_goal)
        t_ext0 = time.perf_counter()
        src = SemanticSource("hybrid")
        facts = src.load_all(core.semantic_scope(spec))
        extract_sec = time.perf_counter() - t_ext0
        t_gen0 = time.perf_counter()
        targets = enumerate_targets(extra_counter(spec), sizes=(1, 2, 3))
        gen_sec = time.perf_counter() - t_gen0
        t_init0 = time.perf_counter()
        init_actions = len(list(generate_ops(
            init_state(spec), facts,
            forbidden=frozenset(int(c) for c in spec.get("forbidden", ())))))
        init_sec = time.perf_counter() - t_init0
        rec = {"case": name, "deck": deck, "starter": starter,
               "goal": raw_goal,
               "semantic_extract_sec": round(extract_sec, 5),
               "target_generation_sec": round(gen_sec, 5),
               "target_counts": {
                   "s1": sum(1 for t in targets if t["size"] == 1),
                   "s2": sum(1 for t in targets if t["size"] == 2),
                   "s3": sum(1 for t in targets if t["size"] == 3)},
               "initial_abstract_actions": init_actions,
               "initial_action_gen_sec": round(init_sec, 5),
               "plan_grid": [], "engine_grid": []}
        solved_plan = None
        for max_exp in out["abstract_budgets"]:
            for tlim in out["wall_limits"]:
                t0 = time.perf_counter()
                res = plan_search(spec, goal, source=src, facts=facts,
                                  algorithm="greedy", heuristic="goal_count",
                                  max_expansions=max_exp, time_limit=tlim)
                st = res.get("stats") or {}
                row = {"max_expansions": max_exp, "time_limit": tlim,
                       "solved": bool(res.get("solved")),
                       "expansions": st.get("expansions"),
                       "stop_reason": st.get("stop_reason"),
                       "abstract_seconds": st.get("abstract_seconds"),
                       "wall_seconds": round(time.perf_counter() - t0, 4),
                       "plan_length": st.get("plan_length")}
                rec["plan_grid"].append(row)
                if res.get("solved") and solved_plan is None:
                    solved_plan = (res, tlim)
        if solved_plan is not None:
            res, _tl = solved_plan
            for nodes in out["engine_node_budgets"]:
                t0 = time.perf_counter()
                ex = PlanExecutor(spec, res["plan"], goal, facts,
                                  corpus=src.corpus, script_source="lua")
                er = ex.run(max_prompts=nodes)
                rec["engine_grid"].append({
                    "node_budget": nodes,
                    "solved": bool(er.get("solved")),
                    "prompts": er.get("prompts"),
                    "steps_done": er.get("steps_done"),
                    "plan_length": er.get("plan_length"),
                    "failure": er.get("failure"),
                    "exec_seconds": round(time.perf_counter() - t0, 4)})
        out["cases"].append(rec)
        src.close()
    path = core.R8_DIR / out_sub / "performance.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    core.write_json(path, out)
    return path


def main():
    print(json.dumps({"performance": str(run_perf())}))


if __name__ == "__main__":
    main()
