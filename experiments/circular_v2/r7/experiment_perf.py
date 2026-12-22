"""Performance, budget, seed, order, and V2 comparison runs for R7."""
import time

from .experiment_b import run_b_forward, run_b_plan, run_v2_comparison
from .milestones import MilestoneObserver
from .core import route_cfg
from .search_runner import run_diag_search


def run_plan_node_time_matrix(spec, node_budgets=(300, 1000, 3000, 10000),
                              time_budgets=(10, 30, 60, 300),
                              seed=7, order="default", root=None,
                              corpus=None, index=None):
    rows = []
    for nb in node_budgets:
        row = run_b_plan(spec, root=root, corpus=corpus, node_budget=nb,
                         time_budget=300.0, seed=seed, order=order,
                         index=index)
        row["sweep"] = "node_budget"
        rows.append(row)
    for tb in time_budgets:
        row = run_b_plan(spec, root=root, corpus=corpus, node_budget=10000,
                         time_budget=float(tb), seed=seed, order=order,
                         index=index)
        row["sweep"] = "time_budget"
        rows.append(row)
    return rows


def run_plan_seed_order_matrix(spec, seeds=(7, 11, 23, 101),
                               orders=("default", "reverse",
                                       "seeded_random", "rotate"),
                               node_budget=300, time_budget=30.0,
                               root=None, corpus=None, index=None):
    rows = []
    for seed in seeds:
        row = run_b_plan(spec, root=root, corpus=corpus,
                         node_budget=node_budget, time_budget=time_budget,
                         seed=seed, order="default", index=index)
        row["sweep"] = "seed"
        rows.append(row)
    for order in orders:
        for seed in (7, 11):
            row = run_b_plan(spec, root=root, corpus=corpus,
                             node_budget=node_budget,
                             time_budget=time_budget, seed=seed,
                             order=order, index=index)
            row["sweep"] = "order"
            rows.append(row)
    return rows


def run_forward_order_matrix(spec, orders=("default", "reverse",
                                           "seeded_random", "rotate"),
                             seeds=(7, 11), node_budget=300,
                             time_budget=30.0, root=None, corpus=None):
    rows = []
    for order in orders:
        for seed in seeds:
            row = run_b_forward(spec, root=root, corpus=corpus,
                                algorithm="dfs", node_budget=node_budget,
                                time_budget=time_budget, seed=seed,
                                order=order)
            rows.append(row)
    return rows


def run_forward_long(spec, algorithm="dfs", node_budget=10000,
                     time_budget=300.0, seed=7, order="default",
                     root=None, corpus=None):
    return run_b_forward(spec, root=root, corpus=corpus,
                         algorithm=algorithm, node_budget=node_budget,
                         time_budget=time_budget, seed=seed, order=order,
                         measure_memory=True)


def run_v2_pair(spec, root=None, corpus=None, node_budget=300,
                time_budget=30.0, seed=7, order="default", index=None):
    return run_v2_comparison(spec, root=root, corpus=corpus,
                             node_budget=node_budget,
                             time_budget=time_budget, seed=seed,
                             order=order, index=index)


def forward_budget_summary(long_row, budgets=(300, 1000, 3000, 10000),
                           time_budgets=(10, 30, 60, 300)):
    """Summarize deterministic DFS thresholds from one long run."""
    hit = long_row.get("goal_hit") or {}
    node = hit.get("node_index")
    tsec = hit.get("time_sec")
    stats = long_row.get("stats", {})
    out = {
        "long_run": {k: long_row.get(k) for k in
                     ("elapsed_sec", "found", "goal_hit", "milestones",
                      "search_elapsed_sec")},
        "long_stats": stats,
        "node_budget_matrix": {str(b): bool(node is not None and node <= b)
                               for b in budgets},
        "time_budget_matrix": {str(t): bool(tsec is not None and tsec <= t)
                               for t in time_budgets},
    }
    return out
