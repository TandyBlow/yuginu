"""Budget/order/time search matrices for Round-4."""
from ..scenarios import make_scenario
from .config import SearchConfig
from .run_jobs import run_jobs, union_metrics


def _cfg(**kw):
    base = dict(script_source="lua", pruning_mode="optimized",
                resource_eval="light", time_budget=None)
    base.update(kw)
    return SearchConfig(**base)


def _payload(spec, cfg, routes, opp):
    return (dict(spec), cfg.as_dict(), routes, opp)


def _budget_section(root, known, workers):
    routes = known["routes"]
    spec = make_scenario()
    algos = ("dfs", "bfs", "fair", "novelty")
    budgets = (100, 300, 800, 1500, 3000)
    jobs = [_payload(spec, _cfg(search_algorithm=a, node_budget=b,
                                time_budget=120.0), routes, "passive")
            for a in algos for b in budgets]
    rows = run_jobs(jobs, workers=workers)
    return {
        "budget_sweep": rows,
        "budget_sweep_union_by_algorithm": {
            a: union_metrics([r for r in rows if r["job"]["algorithm"] == a])
            for a in algos},
    }


def _order_section(root, known, workers, default_rows):
    routes = known["routes"]
    spec = make_scenario()
    algos = ("dfs", "bfs", "fair", "novelty")
    orders = ("label", "reverse", "seeded_random")
    jobs = [_payload(spec, _cfg(search_algorithm=a, node_budget=800,
                                action_order=o, seed=7, time_budget=120.0),
                     routes, "passive")
            for a in algos for o in orders]
    order_rows = run_jobs(jobs, workers=workers)
    all_rows = default_rows + order_rows
    return {
        "order_sweep": all_rows,
        "order_group_union": {
            a: union_metrics([r for r in all_rows if r["job"]["algorithm"] == a])
            for a in algos},
    }


def _seed_section(root, known, workers):
    routes = known["routes"]
    spec = make_scenario()
    jobs = [_payload(spec, _cfg(search_algorithm="dfs", node_budget=800,
                                action_order="seeded_random", seed=s,
                                time_budget=120.0), routes, "passive")
            for s in (1, 7, 13)]
    return {"seed_repeats": run_jobs(jobs, workers=workers)}


def _time_section(root, known, workers, budgets):
    routes = known["routes"]
    spec = make_scenario()
    algos = ("dfs", "bfs", "fair", "novelty")
    jobs = [_payload(spec, _cfg(search_algorithm=a, node_budget=10_000_000,
                                time_budget=t), routes, "passive")
            for a in algos for t in budgets]
    return {"time_sweep": run_jobs(jobs, workers=workers)}


def _opponent_section(root, known, workers):
    routes = known["routes"]
    rows = []
    for opp in ("send", "negate"):
        ospec = make_scenario(name=f"r4_{opp}", opp=opp)
        for order in ("default", "reverse"):
            jobs = [_payload(ospec, _cfg(search_algorithm=a, node_budget=400,
                                         action_order=order, time_budget=60.0),
                             routes, opp)
                    for a in ("dfs", "bfs")]
            rows.extend(run_jobs(jobs, workers=workers))
    return {"opponent_environments": rows}


def _long_section(root, known, workers, algos):
    routes = known["routes"]
    spec = make_scenario()
    jobs = [_payload(spec, _cfg(search_algorithm=a, node_budget=10000,
                                time_budget=600.0), routes, "passive")
            for a in algos]
    return {"long_budget": run_jobs(jobs, workers=workers)}


def run_search_experiments(root, known, workers=4, include_long=False,
                           include_300s=False, existing=None, progress=None):
    out = dict(existing or {})

    def run_section(keys, fn):
        if all(k in out for k in keys):
            return
        out.update(fn())
        if progress:
            progress(out)

    run_section(["budget_sweep", "budget_sweep_union_by_algorithm"],
                lambda: _budget_section(root, known, workers))
    run_section(["order_sweep", "order_group_union"],
                lambda: _order_section(
                    root, known, workers,
                    [r for r in out.get("budget_sweep", [])
                     if r["job"]["node_budget"] == 800
                     and r["job"]["action_order"] == "default"]))
    out.pop("order_new_rows", None)
    run_section(["seed_repeats"], lambda: _seed_section(root, known, workers))
    budgets = (1.0, 5.0, 15.0, 30.0, 60.0) + ((300.0,) if include_300s else ())
    have = {r["job"]["time_budget"] for r in out.get("time_sweep", [])}
    missing = [b for b in budgets if b not in have]
    if missing:
        out["time_sweep"] = out.get("time_sweep", []) +             _time_section(root, known, workers, missing)["time_sweep"]
        if progress:
            progress(out)
    run_section(["opponent_environments"],
                lambda: _opponent_section(root, known, workers))
    if include_long:
        run_section(["long_budget"],
                    lambda: _long_section(root, known, workers, ("dfs", "fair")))
    return out
