"""Paired evaluation runner for R22 controls and ablations."""
import json
import math
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from . import decks_map as DM
from . import executor as EX
from . import graph as GR
from . import paths
from . import planner as PL
from . import plan_state as PS
from . import repair as RP
from . import stats as ST
from .explore import run_explore
from .trace import make_root

METHODS = ["empty", "h1", "r21_p2", "r21_p5", "single", "win_only",
           "failure_only", "balanced", "cross", "hyper", "repair"]


from .evaluate_setup import _filter_graph, _graphs, _r21_wins, wilson
from .evaluate_summary import _chunks, _worker, summarize

METHODS = ["empty", "h1", "r21_p2", "r21_p5", "single", "win_only",
           "failure_only", "balanced", "cross", "hyper", "repair"]



def _run_method(tag, seed, method, db, gset, cfg, r21wins):
    deck, opp = DM.deck_paths(tag)
    t0 = time.perf_counter()
    if method in ("r21_p2", "r21_p5"):
        mode = "P2_plan" if method == "r21_p2" else "P5_online"
        rk = DM.DECKS[tag]["r21_key"]
        key = (mode, rk)
        if rk is None or key not in r21wins:
            return {"win": None, "status": "not_applicable",
                    "source": "frozen_r21"}
        return {"win": seed in r21wins[key], "status": "frozen",
                "source": "frozen_r21"}
    if method == "empty":
        return {"win": False, "status": "empty_db",
                "elapsed": 0.0}
    if method == "h1":
        res = run_explore(
            deck, opp, seed, mode="E2", node_budget=cfg["h1_budget"],
            time_limit=cfg["h1_time"], branch=cfg["h1_branch"],
            viewer=1, stop_on_win=True, max_keep=1, min_depth=4,
            max_actions=260)
        return {"win": bool(res.get("win")),
                "status": res.get("stopped_reason"),
                "nodes": res.get("nodes_used"),
                "elapsed": res.get("elapsed")}
    goal = {"kind": "lethal", "opp_lp": 8000}
    if method in ("single", "hyper"):
        g = gset["single" if method == "single" else "hyper"]
        kwargs = {"max_depth": 1 if method == "single" else cfg["depth"],
                  "max_nodes": 300 if method == "single" else cfg["nodes"],
                  "time_limit": 0.3 if method == "single" else
                  cfg["hyper_time"],
                  "attack_profile": db.get("attack_profile") or {}}
        if method == "hyper":
            kwargs["edge_filter"] = None
        spec, root, corpus = make_root(
            deck, opp, seed, viewer=1, opp_lp=8000)
        st = PS.initial_state(spec, opp_lp=8000, viewer=1)
        plan = PL.plan_to_goal(st, goal, g, **kwargs)
        if not plan.get("ok"):
            return {"win": False, "status": "plan_fail",
                    "failure": plan.get("failure"),
                    "plan_nodes": plan.get("nodes_explored"),
                    "plan_elapsed": plan.get("elapsed")}
        res = EX.execute_plan(
            spec, root, plan, viewer=1, finish=True, goal=goal,
            corpus=corpus, return_route=False,
            attack_profile=db.get("attack_profile") or {},
            time_limit=cfg["exec_time"])
        return {"win": bool(res.get("win")),
                "verified": res.get("verified"),
                "status": res.get("status"),
                "plan_depth": plan.get("depth"),
                "plan_nodes": plan.get("nodes_explored"),
                "failure": (res.get("failure") or {}).get("type"),
                "elapsed": round(time.perf_counter() - t0, 4)}
    g = gset[method]
    pkw = {"max_depth": cfg["depth"], "max_nodes": cfg["nodes"],
           "time_limit": cfg["hyper_time"]}
    if method == "cross":
        pkw["require_cross_trajectory"] = True
    res = RP.repair_plan(
        deck, opp, seed, db, graph=g, goal=goal,
        max_attempts=cfg["repair_attempts"], return_route=False,
        planner_kwargs=pkw,
        executor_kwargs={"time_limit": cfg["exec_time"]})
    return {"win": bool(res.get("win")),
            "verified": res.get("verified"),
            "status": res.get("failure") or "win",
            "attempts": len(res.get("attempts") or []),
            "plan_depth": (len(res.get("steps") or [])
                           if res.get("ok") else None),
            "elapsed": res.get("elapsed"),
            "provenance": (res.get("provenance") or {}).get(
                "must_be_cross_trajectory") if res.get("ok") else None}




def run_cli(args):
    methods = [m.strip() for m in args.methods.split(",") if m.strip()]
    bad = [m for m in methods if m not in METHODS]
    if bad:
        raise SystemExit(f"unknown methods: {bad}")
    tags = list(DM.DECKS) if args.deck == "all" else [args.deck]
    seeds = DM.parse_seeds(args.seeds)
    cfg = {"h1_budget": 250, "h1_time": 3.5, "h1_branch": 4,
           "depth": 8, "nodes": args.hyper_nodes,
           "hyper_time": args.hyper_time, "exec_time": 4.0,
           "repair_attempts": args.repair_attempts}
    out_path = Path(args.out) if args.out else \
        paths.OUT / f"eval_{'_'.join(tags)}_{seeds[0]}_{seeds[-1]}.json"
    if not out_path.is_absolute():
        out_path = paths.ROOT / out_path
    old = []
    if out_path.exists():
        try:
            old = json.loads(out_path.read_text(encoding="utf-8")).get(
                "records") or []
        except Exception:
            old = []
    done = {(r["deck"], r["seed"], r["method"]) for r in old}
    tasks = []
    for tag in tags:
        recs_for_tag = [r for r in old if r["deck"] == tag]
        done_seeds = {}
        for r in recs_for_tag:
            done_seeds.setdefault(r["seed"], set()).add(r["method"])
        todo = [s for s in seeds
                if not set(methods) <= done_seeds.get(s, set())]
        for ch in _chunks(todo, args.workers):
            tasks.append((tag, ch, methods, cfg))
    recs = list(old)
    if tasks:
        workers = max(1, min(args.workers, len(tasks)))
        if workers == 1:
            for t in tasks:
                recs.extend(_worker(t))
        else:
            with ProcessPoolExecutor(max_workers=workers) as ex:
                futs = [ex.submit(_worker, t) for t in tasks]
                for f in as_completed(futs):
                    recs.extend(f.result())
    recs.sort(key=lambda r: (r["deck"], r["seed"], r["method"]))
    out = {"definitions": {
        "h1": "R18 H1-ordered DFS explorer, E2 mode, 250 nodes/3.5s",
        "r21_p2": "frozen R21 P2 T1 parameterized plan on same seeds",
        "r21_p5": "frozen R21 P5 public online policy on same seeds",
        "single": "R22 all local tactics, planner depth<=1",
        "win_only": "R22 planner over tactics with win-source support",
        "failure_only": "R22 planner over tactics with failure-source support",
        "balanced": "R22 planner over conservation-balanced tactics",
        "cross": "R22 planner requiring cross-trajectory support",
        "hyper": "R22 hypergraph planner full local DB",
        "repair": "R22 planner + executor failure-feedback repair",
        "empty": "empty DB baseline (A)"},
        "config": cfg, "seeds": seeds, "methods": methods,
        "summary": {}, "records": recs,
        "generated": time.strftime("%Y-%m-%d %H:%M:%S")}
    for tag in tags:
        sub = [r for r in recs if r["deck"] == tag]
        out["summary"][tag] = summarize(sub, methods)
    paths.ensure(out_path.parent)
    paths.write_json(out_path, out)
    slim = {t: {m: {"n": v["n"], "wins": v["wins"],
                    "rate": v["win_rate"], "ci95": v["ci95"]}
                for m, v in s["methods"].items()}
            for t, s in out["summary"].items()}
    print(json.dumps({"out": str(out_path), "summary": slim},
                     ensure_ascii=False, indent=1))
    return 0
