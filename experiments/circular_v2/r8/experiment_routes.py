"""Solve and persist representative engine-verified routes with witness entries."""
import json
import time

from . import core
from .executor import PlanExecutor
from .goalcheck import normalize_goal
from .planner import plan_search
from .semantics import SemanticSource

ROUTES = [
    ("elf_full", "elf", core.ELF_CAND, 13597785,
     {"field": [84815190, 50954680], "faceup_szone": [24092792, 64491754],
      "hand": [56651978]}, 2500),
    ("elf_pair", "elf", core.ELF_CAND, 13597785,
     {"field": [84815190, 50954680]}, 1500),
    ("elf_22850702", "elf", core.ELF_CAND, 13597785,
     {"field": [22850702]}, 1500),
    ("elf_87188910", "elf", core.ELF_CAND, 13597785,
     {"field": [87188910]}, 4000),
    ("math_88021907", "math", core.MATH_CAND, 36521307,
     {"field": [88021907]}, 1500),
    ("math_64211118", "math", core.MATH_CAND, 36521307,
     {"field": [64211118]}, 2500),
    ("math_set_fact", "math", core.MATH_CAND, 36521307,
     {"set": [87804365]}, 1000),
    ("nine_61245672", "nine", "nine", 36521307,
     {"field": [61245672]}, 1000),
]


def solve_route(name, kind, deck, starter, raw_goal, max_exp=1500):
    spec = (core.nine_spec(starter) if deck == "nine"
            else core.starter_spec(deck, starter))
    src = SemanticSource("hybrid")
    facts = src.load_all(core.semantic_scope(spec))
    goal = normalize_goal(raw_goal)
    t0 = time.perf_counter()
    res = plan_search(spec, goal, source=src, facts=facts,
                      algorithm="greedy", heuristic="goal_count",
                      max_expansions=max_exp, time_limit=20.0)
    stats = res.get("stats") or {}
    rec = {"name": name, "kind": kind, "deck": deck, "starter": starter,
           "goal": raw_goal, "plan": res.get("plan") or [],
           "stats": stats, "solved_abstract": bool(res.get("solved")),
           "engine_verified": False, "entries": [], "trace": [],
           "plan_seconds": stats.get("abstract_seconds")}
    if res.get("solved"):
        ex = PlanExecutor(spec, res["plan"], goal, facts,
                          corpus=src.corpus, script_source="lua")
        er = ex.run()
        rec.update({
            "engine_verified": bool(er.get("solved")),
            "steps_done": er.get("steps_done"),
            "plan_length": er.get("plan_length"),
            "failure": er.get("failure"),
            "final": er.get("final"),
            "goal_missing": er.get("goal_missing"),
            "entries": er.get("entries") or [],
            "trace": er.get("trace") or [],
            "exec_seconds": er.get("elapsed_sec"),
        })
    rec["wall_seconds"] = round(time.perf_counter() - t0, 4)
    src.close()
    return rec


def run_routes(out_sub="r8_routes"):
    rows = []
    for item in ROUTES:
        rows.append(solve_route(*item))
    out = {"schema": "r8_routes_v1", "routes": rows}
    path = core.R8_DIR / out_sub / "routes.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    core.write_json(path, out)
    return path


def main():
    print(json.dumps({"routes": str(run_routes())}))


if __name__ == "__main__":
    main()
