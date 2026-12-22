"""Experiment A: independent targetless search + auto-generated subgoals."""
import time

from .auto_targets import generate_auto_targets
from .core import route_cfg
from .plan_guide import build_plan_guide
from .search_goals import goal_fn_for, normalize_goal
from .search_runner import run_diag_search
from .semantics import SemanticIndex


class GenericExtraObserver:
    """Track generic extra-deck monsters seen on field, from deck contents."""
    def __init__(self, extra_codes, self_player=0):
        self.extra = {int(c) for c in extra_codes}
        self.self_player = int(self_player)
        self.first_extra_field = {}
        self.max_extra_on_field = 0
        self.best_field = []

    def hook(self, ev):
        if ev.get("kind") != "node" or not ev.get("snapshot"):
            return
        z = ev["snapshot"].get("zones", {}).get(str(self.self_player), {})
        field = [int(x["code"]) for x in z.get("mzone", ())]
        extras = sorted(set(field) & self.extra)
        if len(extras) > self.max_extra_on_field:
            self.max_extra_on_field = len(extras)
            self.best_field = extras
        for code in extras:
            if code not in self.first_extra_field:
                self.first_extra_field[code] = {
                    "node_index": ev.get("node_index"),
                    "time_sec": ev.get("time_sec"),
                    "depth": ev.get("depth")}

    def to_dict(self):
        return {"max_extra_monsters_on_field": self.max_extra_on_field,
                "best_extra_field": self.best_field,
                "first_extra_field": self.first_extra_field}


def _stats_of(out):
    st = out["result"].get("stats", {})
    d = st.get("decisions") or 0
    b = st.get("branches_generated") or 0
    return {
        "nodes_explored": st.get("nodes_explored"),
        "decisions": d, "branches_generated": b,
        "avg_branching": round(b / d, 4) if d else None,
        "fresh_sessions": st.get("fresh_sessions"),
        "unique_states": st.get("unique_states"),
        "max_depth_reached": st.get("max_depth_reached"),
        "pruned_duplicate_states": st.get("pruned_duplicate_states"),
        "pruned_cycles": st.get("pruned_cycles"),
        "python_peak_kb": st.get("python_peak_kb"),
        "python_retained_kb": st.get("python_retained_kb"),
        "budget": st.get("budget"),
        "search_elapsed_sec": st.get("elapsed_sec"),
    }


def run_a_targetless(spec, root=None, corpus=None, node_budget=300,
                     time_budget=30.0, seed=7, order="default",
                     script_source="lua"):
    observer = GenericExtraObserver(spec.get("extra", ()),
                                    spec.get("self_player", 0))
    cfg = route_cfg(node_budget=node_budget, time_budget=time_budget,
                    action_order=order, seed=seed, script_source=script_source)
    out = run_diag_search(spec, cfg, "dfs", root=root, corpus=corpus,
                          recorder=observer, goal_fn=None, measure_memory=True)
    return {
        "kind": "targetless_forward_dfs",
        "elapsed_sec": out["elapsed_sec"],
        "found_target": False,
        "generic_extra_seen": observer.to_dict(),
        "stats": _stats_of(out),
        "node_budget": node_budget, "time_budget": time_budget,
        "seed": seed, "order": order, "script_source": script_source,
    }


def run_a_generic_subgoals(spec, root=None, corpus=None, count=3,
                           node_budget=300, time_budget=30.0, seed=7,
                           order="default", script_source="lua",
                           auto=None, index=None):
    auto = auto or generate_auto_targets(spec, index=index)
    subgoals = list(auto.get("subgoals") or ())[:int(count)]
    own_index = index is None
    index = index or SemanticIndex()
    rows = []
    try:
        for sub in subgoals:
            goals = normalize_goal(sub)
            t_plan = time.perf_counter()
            guide, plan_res = build_plan_guide(
                spec, goals, index, max_expansions=15000,
                time_limit=min(10.0, max(1.0, time_budget)))
            plan_sec = round(time.perf_counter() - t_plan, 4)
            observer = GenericExtraObserver(spec.get("extra", ()),
                                            spec.get("self_player", 0))
            cfg = route_cfg(node_budget=node_budget, time_budget=time_budget,
                            action_order=order, seed=seed,
                            script_source=script_source)
            out = run_diag_search(
                spec, cfg, "dfs", root=root, corpus=corpus, recorder=observer,
                goal_fn=goal_fn_for(goals, spec.get("self_player", 0)),
                context_order_fn=guide.order, measure_memory=True)
            hit = out["result"].get("goal_hit")
            rows.append({
                "subgoal": sub,
                "plan_found": bool(plan_res.get("found")),
                "plan_expansions": plan_res.get("expansions"),
                "plan_steps": len(plan_res.get("plan") or ()),
                "plan_elapsed_sec": plan_sec,
                "search_found": bool(hit),
                "search_goal_node": hit.get("node_index") if hit else None,
                "search_elapsed_sec": out["elapsed_sec"],
                "generic_extra_seen": observer.to_dict(),
                "stats": _stats_of(out),
            })
    finally:
        if own_index:
            index.close()
    return {"kind": "auto_generic_subgoals", "rows": rows,
            "node_budget": node_budget, "time_budget": time_budget,
            "seed": seed, "order": order, "script_source": script_source}
