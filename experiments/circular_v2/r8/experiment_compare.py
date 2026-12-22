"""Planner comparison and three semantic-source comparison experiments."""
import json
import time
import tracemalloc

from . import core
from .actions import generate_ops
from .executor import PlanExecutor
from .goalcheck import normalize_goal
from .planner import plan_search
from .semantics import MODES, SemanticSource
from .state import init_state


def _run_goal(spec, goal, source, facts, algo, heur, max_exp, tlim):
    t0 = time.perf_counter()
    res = plan_search(spec, goal, source=source, facts=facts,
                      algorithm=algo, heuristic=heur,
                      max_expansions=max_exp, time_limit=tlim)
    stats = res.get("stats") or {}
    out = {"solved_abstract": bool(res.get("solved")),
           "expansions": stats.get("expansions"),
           "generated": stats.get("generated"),
           "stop_reason": stats.get("stop_reason"),
           "plan_length": stats.get("plan_length"),
           "abstract_seconds": stats.get("abstract_seconds"),
           "wall_seconds": round(time.perf_counter() - t0, 4),
           "stale_skipped": stats.get("stale_skipped"),
           "reopened_lower_g": stats.get("reopened_lower_g")}
    if res.get("solved"):
        ex = PlanExecutor(spec, res["plan"], goal, facts,
                          corpus=source.corpus, script_source="lua")
        er = ex.run()
        out["engine_verified"] = bool(er.get("solved"))
        out["exec_failure"] = er.get("failure")
        out["steps_done"] = er.get("steps_done")
        out["plan_length_exec"] = er.get("plan_length")
        out["exec_seconds"] = er.get("elapsed_sec")
        out["plan_steps"] = res["plan"]
    return out


def planner_compare(out_sub="r8_planner_compare"):
    cases = [
        ("elf_pair", core.ELF_CAND, 13597785, {"field": [84815190, 50954680]}),
        ("elf_full", core.ELF_CAND, 13597785,
         {"field": [84815190], "faceup_szone": [64491754, 24092792],
          "hand": [56651978]}),
        ("elf_22850702", core.ELF_CAND, 13597785, {"field": [22850702]}),
        ("elf_87188910", core.ELF_CAND, 13597785, {"field": [87188910]}),
        ("math_88021907", core.MATH_CAND, 36521307, {"field": [88021907]}),
        ("math_64211118", core.MATH_CAND, 36521307, {"field": [64211118]}),
    ]
    combos = [("greedy", "goal_count"), ("astar", "goal_count"),
              ("astar", "h_add"), ("astar", "h_max")]
    rows = []
    for name, deck, starter, g in cases:
        spec = core.starter_spec(deck, starter)
        src = SemanticSource("hybrid")
        facts = src.load_all(core.semantic_scope(spec))
        goal = normalize_goal(g)
        for algo, heur in combos:
            row = {"case": name, "goal": g, "deck": deck,
                   "starter": starter, "algorithm": algo,
                   "heuristic": heur}
            row.update(_run_goal(spec, goal, src, facts, algo, heur,
                                 max_exp=1200, tlim=8.0))
            row.pop("plan_steps", None)
            rows.append(row)
        src.close()
    path = core.R8_DIR / out_sub / "planner_compare.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    core.write_json(path, {"schema": "r8_planner_compare_v1",
                           "max_expansions": 1200, "time_limit": 8.0,
                           "rows": rows})
    return path


def v2_modes_compare(out_sub="r8_v2_modes"):
    cases = [
        ("elf_13597785", core.ELF_CAND, 13597785,
         [{"field": [84815190, 50954680]},
          {"field": [84815190], "faceup_szone": [64491754, 24092792],
           "hand": [56651978]}]),
        ("math_36521307", core.MATH_CAND, 36521307,
         [{"field": [88021907]}, {"field": [64211118]}]),
    ]
    out = {"schema": "r8_v2_modes_v1", "modes": {}}
    for mode in MODES:
        m_rows = []
        for case_name, deck, starter, goals in cases:
            spec = core.starter_spec(deck, starter)
            src = SemanticSource(mode)
            tracemalloc.start()
            t0 = time.perf_counter()
            facts = src.load_all(core.semantic_scope(spec))
            extract_wall = time.perf_counter() - t0
            current, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            metrics = src.metrics()
            init_actions = len(list(generate_ops(
                init_state(spec), facts,
                forbidden=frozenset(int(c) for c in spec.get("forbidden", ())))))
            missing = sorted(c for c, f in facts.items()
                             if f.get("missing_source"))
            case_out = {
                "deck": deck, "starter": starter, "metrics": metrics,
                "extract_wall_sec": round(extract_wall, 4),
                "tracemalloc_peak_kb": round(peak / 1024.0, 1),
                "initial_abstract_actions": init_actions,
                "missing_source_codes": missing, "goals": [],
            }
            for g in goals:
                goal = normalize_goal(g)
                r = _run_goal(spec, goal, src, facts, "greedy",
                              "goal_count", max_exp=2500, tlim=12.0)
                r.pop("plan_steps", None)
                r["goal"] = g
                case_out["goals"].append(r)
            m_rows.append(case_out)
            src.close()
        out["modes"][mode] = m_rows
    path = core.R8_DIR / out_sub / "v2_modes.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    core.write_json(path, out)
    return path


def main():
    p1 = planner_compare()
    p2 = v2_modes_compare()
    print(json.dumps({"planner_compare": str(p1), "v2_modes": str(p2)}))


if __name__ == "__main__":
    main()
