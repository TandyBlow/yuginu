"""Parallel, resumable target solving with per-target cached results."""
import multiprocessing as mp
import time
from pathlib import Path

from .core import (R8_DIR, load_cards, read_json, semantic_scope, write_json)
from .executor import PlanExecutor
from .planner import plan_search
from .repair import plan_with_repair
from .semantics import SemanticSource
from .targets import classify_outcome, target_profile

_W = {}


def _init_worker(spec, mode, root):
    src = SemanticSource(mode, root=root)
    facts = src.load_all(semantic_scope(spec))
    _W.clear()
    _W.update(spec=spec, source=src, facts=facts)


def _solve_task(task):
    spec, src, facts = _W["spec"], _W["source"], _W["facts"]
    goal = task["goal"]
    cfg = task["cfg"]
    t0 = time.perf_counter()
    plan_res = plan_search(
        spec, goal, source=src, facts=facts, algorithm=cfg["algorithm"],
        heuristic=cfg["heuristic"],
        max_expansions=int(cfg["max_expansions"]),
        time_limit=float(cfg["time_limit"]))
    plan_sec = time.perf_counter() - t0
    exec_res = None
    repair_res = None
    t1 = time.perf_counter()
    if plan_res.get("solved"):
        if cfg.get("repair"):
            repair_res = plan_with_repair(
                spec, goal, source=src, facts=facts,
                algorithm=cfg["algorithm"], heuristic=cfg["heuristic"],
                max_expansions=int(cfg["max_expansions"]),
                time_limit=float(cfg["time_limit"]),
                max_repairs=int(cfg.get("max_repairs", 2)),
                corpus=src.corpus, script_source=cfg.get("script_source", "lua"))
            exec_res = repair_res.get("exec_res")
        else:
            ex = PlanExecutor(spec, plan_res["plan"], goal, facts,
                              corpus=src.corpus,
                              script_source=cfg.get("script_source", "lua"))
            exec_res = ex.run()
    exec_sec = time.perf_counter() - t1
    row = {
        "id": task["id"], "size": task["size"], "codes": task["codes"],
        "goal": goal, "profile": task["profile"],
        "plan": {"solved": bool(plan_res.get("solved")),
                 "stats": plan_res.get("stats"),
                 "steps": plan_res.get("plan") or []},
        "exec": _compact_exec(exec_res),
        "timings": {
            "plan_sec": round(plan_sec, 6),
            "exec_sec": round(exec_sec, 6),
            "abstract_sec": round(
                float((plan_res.get("stats") or {}).get("abstract_seconds") or 0),
                6),
        },
        "outcome": classify_outcome(
            plan_res, exec_res, task["profile"],
            engine_error=bool(exec_res and
                              str((exec_res.get("failure") or {}).get("reason", ""))
                              .startswith(("protocol", "error")))),
    }
    if repair_res is not None:
        row["repair"] = {
            "repairs": repair_res.get("repairs"),
            "attempts": repair_res.get("attempts"),
            "constraints": repair_res.get("constraints"),
            "diagnosis": repair_res.get("diagnosis"),
        }
    if exec_res is not None and exec_res.get("solved"):
        row["witness_entries"] = exec_res.get("entries") or []
        row["witness_trace"] = exec_res.get("trace") or []
        row["final_summary"] = exec_res.get("final")
    return row


def _compact_exec(exec_res):
    if exec_res is None:
        return None
    return {
        "solved": bool(exec_res.get("solved")),
        "end_status": exec_res.get("end_status"),
        "plan_executed": exec_res.get("plan_executed"),
        "steps_done": exec_res.get("steps_done"),
        "plan_length": exec_res.get("plan_length"),
        "prompts": exec_res.get("prompts"),
        "elapsed_sec": exec_res.get("elapsed_sec"),
        "failure": exec_res.get("failure"),
        "notes": exec_res.get("notes"),
        "goal_missing": exec_res.get("goal_missing"),
        "goal_hit_step": exec_res.get("goal_hit_step"),
        "core_errors": exec_res.get("core_errors"),
        "final": exec_res.get("final"),
    }


def prepare_tasks(spec, targets, source, facts, cfg):
    tasks = []
    scope = semantic_scope(spec)
    combo_cache = {}
    for t in targets:
        profile = target_profile(facts, scope, t["goal"], spec=spec,
                                 combo_cache=combo_cache)
        task = {
            "id": t["id"], "size": t["size"], "codes": t["codes"],
            "goal": t["goal"], "profile": profile, "cfg": dict(cfg),
        }
        prof = task["profile"]
        if prof.get("statically_impossible") or prof.get("semantics_unsupported"):
            row = {
                "id": task["id"], "size": task["size"],
                "codes": task["codes"], "goal": task["goal"],
                "profile": prof, "plan": {"solved": False, "stats": None,
                                          "steps": []},
                "exec": None, "timings": {"plan_sec": 0.0, "exec_sec": 0.0,
                                          "abstract_sec": 0.0},
                "outcome": classify_outcome(None, None, prof),
                "skipped_by_profile": True,
            }
            task["precomputed_row"] = row
        tasks.append(task)
    return tasks


def run_sweep(spec, targets, out_sub, cfg, mode="hybrid", root=None,
              workers=1, force=False):
    out_dir = R8_DIR / str(out_sub)
    tdir = out_dir / "targets"
    tdir.mkdir(parents=True, exist_ok=True)
    src = SemanticSource(mode, root=root)
    facts = src.load_all(semantic_scope(spec))
    tasks = prepare_tasks(spec, targets, src, facts, cfg)
    rows, todo = [], []
    for task in tasks:
        path = tdir / f"{task['id']}.json"
        if path.exists() and not force:
            rows.append(read_json(str(path)))
        elif task.get("precomputed_row") is not None:
            write_json(path, task["precomputed_row"])
            rows.append(task["precomputed_row"])
        else:
            todo.append((task, path))
    t0 = time.perf_counter()
    if todo:
        if workers and workers > 1:
            root_s = str(src.root)
            path_by_id = {t["id"]: p for t, p in todo}
            with mp.Pool(processes=int(workers), initializer=_init_worker,
                         initargs=(spec, mode, root_s)) as pool:
                for row in pool.imap_unordered(
                        _solve_task, [t for t, _p in todo]):
                    write_json(path_by_id[row["id"]], row)
                    rows.append(row)
        else:
            _init_worker(spec, mode, str(src.root))
            for task, path in todo:
                row = _solve_task(task)
                write_json(path, row)
                rows.append(row)
    elapsed = time.perf_counter() - t0
    counts = {}
    for r in rows:
        counts[r["outcome"]] = counts.get(r["outcome"], 0) + 1
    summary = {
        "out_sub": str(out_sub), "mode": mode, "cfg": cfg,
        "target_count": len(targets), "solved_now": len(todo),
        "elapsed_sec": round(elapsed, 4),
        "outcome_counts": counts,
        "semantic_metrics": src.metrics(),
        "targets_by_size": {
            str(k): sum(1 for t in targets if t["size"] == k)
            for k in sorted({t["size"] for t in targets})},
    }
    write_json(out_dir / "summary.json", summary)
    src.close()
    return {"summary": summary, "rows": rows, "out_dir": str(out_dir)}
