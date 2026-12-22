"""Experiment B: search with only the specified endboard target."""
import time

from .core import route_cfg
from .milestones import MilestoneObserver
from .plan_guide import build_plan_guide
from ..r4.orders import make_order_fn as make_r4_order
from .search_goals import B_ENDBOARD_GOAL, goal_fn_for
from .search_runner import run_diag_search
from .semantics import SemanticIndex


def _order_parts(order, seed):
    cfg_order = order if order in ("default", "natural", "label",
                                   "reverse") else "default"
    return cfg_order, make_r4_order(order, seed)


def _search_summary(out, observer, extra=None):
    r = out["result"]
    st = r.get("stats", {})
    hit = r.get("goal_hit")
    decisions = st.get("decisions") or 0
    branches = st.get("branches_generated") or 0
    row = {
        "algorithm": out.get("algorithm"),
        "elapsed_sec": out.get("elapsed_sec"),
        "search_elapsed_sec": st.get("elapsed_sec"),
        "found": bool(hit),
        "goal_hit": ({"node_index": hit.get("node_index"),
                      "depth": hit.get("depth"),
                      "time_sec": hit.get("time_sec"),
                      "prefix_len": len(hit.get("prefix", ()))}
                     if hit else None),
        "milestones": observer.to_dict(),
        "stats": {
            "nodes_explored": st.get("nodes_explored"),
            "decisions": decisions,
            "branches_generated": branches,
            "avg_branching": round(branches / decisions, 4) if decisions else None,
            "fresh_sessions": st.get("fresh_sessions"),
            "unique_states": st.get("unique_states"),
            "max_depth_reached": st.get("max_depth_reached"),
            "pruned_duplicate_states": st.get("pruned_duplicate_states"),
            "pruned_cycles": st.get("pruned_cycles"),
            "replay_sec": st.get("replay_sec"),
            "settle_sec": st.get("settle_sec"),
            "python_peak_kb": st.get("python_peak_kb"),
            "python_retained_kb": st.get("python_retained_kb"),
            "budget": st.get("budget"),
            "script_fallbacks": st.get("script_fallbacks"),
        },
    }
    if extra:
        row.update(extra)
    if hit and extra and extra.get("keep_prefix"):
        row["prefix"] = hit.get("prefix")
    return row


def run_b_plan(spec, root=None, corpus=None, node_budget=300,
               time_budget=30.0, seed=7, order="default",
               script_source="lua", goal=None, index=None, guide=None,
               max_expansions=30000, plan_time_limit=20.0, keep_prefix=False):
    goal = goal or B_ENDBOARD_GOAL
    self_player = int(spec.get("self_player", 0))
    plan_info = None
    if guide is None:
        own_index = index is None
        index = index or SemanticIndex()
        t_plan = time.perf_counter()
        guide, plan_res = build_plan_guide(
            spec, goal, index, max_expansions=max_expansions,
            time_limit=min(plan_time_limit, max(0.5, time_budget)))
        plan_info = {
            "plan_found": bool(plan_res.get("found")),
            "plan_expansions": plan_res.get("expansions"),
            "plan_visited": plan_res.get("visited"),
            "plan_steps": len(plan_res.get("plan") or ()),
            "plan_elapsed_sec": round(time.perf_counter() - t_plan, 4),
            "plan_goal_left": plan_res.get("goal_left"),
        }
        if own_index:
            index.close()
    observer = MilestoneObserver(self_player)
    cfg_order, order_fn = _order_parts(order, seed)
    cfg = route_cfg(node_budget=node_budget, time_budget=time_budget,
                    action_order=cfg_order, seed=seed,
                    script_source=script_source)
    out = run_diag_search(spec, cfg, "dfs", root=root, corpus=corpus,
                          order_fn=order_fn, recorder=observer,
                          goal_fn=goal_fn_for(goal, self_player),
                          context_order_fn=guide.order, measure_memory=True)
    extra = {"script_source": script_source, "node_budget": node_budget,
             "time_budget": time_budget, "seed": seed, "order": order,
             "keep_prefix": keep_prefix}
    if plan_info is not None:
        extra["planning"] = plan_info
    return _search_summary(out, observer, extra)


def run_b_forward(spec, root=None, corpus=None, algorithm="dfs",
                  node_budget=300, time_budget=30.0, seed=7,
                  order="default", script_source="lua", goal=None,
                  measure_memory=True):
    goal = goal or B_ENDBOARD_GOAL
    self_player = int(spec.get("self_player", 0))
    observer = MilestoneObserver(self_player)
    cfg_order, order_fn = _order_parts(order, seed)
    cfg = route_cfg(node_budget=node_budget, time_budget=time_budget,
                    action_order=cfg_order, seed=seed,
                    script_source=script_source)
    out = run_diag_search(spec, cfg, algorithm, root=root, corpus=corpus,
                          order_fn=order_fn, recorder=observer,
                          goal_fn=goal_fn_for(goal, self_player),
                          measure_memory=measure_memory)
    extra = {"script_source": script_source, "node_budget": node_budget,
             "time_budget": time_budget, "seed": seed, "order": order}
    return _search_summary(out, observer, extra)


def run_v2_comparison(spec, root=None, corpus=None, node_budget=300,
                      time_budget=30.0, seed=7, order="default",
                      index=None):
    out = {}
    for src in ("lua", "v2"):
        out[src] = run_b_plan(spec, root=root, corpus=corpus,
                              node_budget=node_budget,
                              time_budget=time_budget, seed=seed,
                              order=order, script_source=src, index=index)
    return out
