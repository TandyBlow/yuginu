"""Heuristic-free fair-budget forward search for R25.10.1."""
import time
from collections import defaultdict

from experiments.circular_v2.r2510 import state as ST

from experiments.circular_v2.r25101 import formal_key as FK
from experiments.circular_v2.r25101 import formal_moves as FM
from experiments.circular_v2.r25101 import formal_patch as FP
from experiments.circular_v2.r25101 import formal_record as FR


from experiments.circular_v2.r25101.formal_search_init import (
    branch_of, _route_interesting, make_initial)

def run_formal(pool, target, opts=None, max_depth=10, max_expansions=4000,
               frontier_cap=400, per_branch_cap=0, time_limit=120.0,
               goal=None, initial_state=None, extra_slots=(), extra_cids=(),
               keep_first_layer=True, routes_per_branch=4,
               experiment="", collect_all_goals=True):
    FP.patch_formal()
    opts = FP.formal_opts(**(opts or {}))
    t0 = time.time()
    st0 = initial_state or make_initial(target, extra_slots, extra_cids)
    frontier = [st0]
    seen = {FK.state_key(st0)}
    dom_index = defaultdict(list)
    stats = {
        "expanded": 0, "visited": 1, "dedup_merges": 0,
        "dominated_prunes": 0, "frontier_prunes": 0,
        "levels": [], "stop_reason": "depth", "seconds": 0.0,
        "per_branch": {}, "budget": {
            "max_depth": max_depth, "max_expansions": max_expansions,
            "frontier_cap": frontier_cap, "per_branch_cap": per_branch_cap,
            "time_limit": time_limit},
    }
    branch_expansions = defaultdict(int)
    branch_states = defaultdict(int)
    branch_routes = defaultdict(list)
    branch_pruned = defaultdict(int)
    route_seen = set()
    saved = []
    first_layer = []
    goal_states = []

    def add_route(st):
        if not _route_interesting(st):
            return
        rec = FR.record_route(pool, st, target, experiment=experiment,
                              opts=opts)
        sig = (branch_of(st), tuple(r.get("route_id") for r in [rec]),
               tuple(rec["capability_predicates"]))
        if rec["route_id"] in route_seen:
            return
        route_seen.add(rec["route_id"])
        b = branch_of(st)
        if goal is not None and FK.goal_check(st, goal):
            rec["goal_met"] = True
            goal_states.append(rec)
        if len(branch_routes[b]) < routes_per_branch or (
                goal is not None and FK.goal_check(st, goal)):
            branch_routes[b].append(rec)
            saved.append(rec)

    for depth in range(max_depth + 1):
        if time.time() - t0 > time_limit:
            stats["stop_reason"] = "time_budget"
            break
        if stats["expanded"] >= max_expansions:
            stats["stop_reason"] = "expansion_budget"
            break
        t_level = time.time()
        cand = []
        dom_ids = set()
        for st in frontier:
            if time.time() - t0 > time_limit:
                break
            if stats["expanded"] >= max_expansions:
                break
            bk = branch_of(st)
            if per_branch_cap and branch_expansions[bk] >= per_branch_cap:
                branch_pruned[bk] += 1
                continue
            moves = FM.expand_formal(st, pool, opts)
            branch_expansions[bk] += 1
            stats["expanded"] += 1
            for mv in moves:
                for ns in FM.apply_move_formal(st, pool, mv, opts):
                    k = FK.state_key(ns)
                    if k in seen:
                        stats["dedup_merges"] += 1
                        continue
                    gk = FK.gameplay_key(ns)
                    if any(FK.requirement_dominates(o, ns)
                           for o in dom_index[gk]):
                        stats["dominated_prunes"] += 1
                        continue
                    kept = []
                    for o in dom_index[gk]:
                        if FK.requirement_dominates(ns, o):
                            dom_ids.add(id(o))
                        else:
                            kept.append(o)
                    dom_index[gk] = kept + [ns]
                    seen.add(k)
                    stats["visited"] += 1
                    b = branch_of(ns)
                    branch_states[b] += 1
                    cand.append(ns)
                    if depth <= 1 and _route_interesting(ns):
                        add_route(ns)
                    if goal is not None and FK.goal_check(ns, goal):
                        if collect_all_goals or len(goal_states) < 200:
                            add_route(ns)
        cand = [s for s in cand if id(s) not in dom_ids]
        if not cand:
            stats["stop_reason"] = "exhausted"
            break
        if depth == 0:
            if keep_first_layer:
                for st in cand:
                    first_layer.append(FR.first_layer_entry(pool, st))
            # keep all first-level states, fair order
            kept = cand[:max(frontier_cap, len(cand))]
        else:
            groups = defaultdict(list)
            for st in cand:
                groups[branch_of(st)].append(st)
            for b in groups:
                groups[b].sort(key=lambda s: (
                    len(s["opening"]), bool(s["normal_used"]),
                    len(s.get("locks") or ()), FK.state_key(s)))
            kept, order = [], sorted(groups)
            while len(kept) < frontier_cap:
                progressed = False
                for b in order:
                    if groups[b] and len(kept) < frontier_cap:
                        kept.append(groups[b].pop(0))
                        progressed = True
                if not progressed:
                    break
            stats["frontier_prunes"] += max(0, len(cand) - len(kept))
        for st in kept:
            if depth >= 1 and _route_interesting(st):
                add_route(st)
        stats["levels"].append({
            "depth": depth + 1, "children": len(cand),
            "kept": len(kept), "expansions": stats["expanded"],
            "level_seconds": round(time.time() - t_level, 3),
            "branches": len(set(branch_of(s) for s in kept))})
        frontier = kept
    stats["seconds"] = round(time.time() - t0, 2)
    for b in sorted(set(list(branch_expansions) + list(branch_pruned))):
        stats["per_branch"][b] = {
            "expansions": branch_expansions[b],
            "states": branch_states[b],
            "pruned_budget": branch_pruned[b],
            "budget_hit": bool(per_branch_cap and
                               branch_expansions[b] >= per_branch_cap),
            "first_route": bool(branch_routes[b]),
        }
    # select routes: goal states first, then per-branch diversity
    routes = []
    seen_ids = set()
    for r in goal_states + saved:
        if r["route_id"] in seen_ids:
            continue
        seen_ids.add(r["route_id"])
        routes.append(r)
    complete = stats["stop_reason"] == "exhausted"
    if complete:
        status = FK.VERIFIED if routes else FK.PROVEN_IMPOSSIBLE
    elif stats["stop_reason"] in ("time_budget", "expansion_budget",
                                  "depth"):
        status = FK.BUDGET_EXHAUSTED
    else:
        status = FK.UNKNOWN
    return {
        "experiment": experiment, "target": int(target),
        "search_opts": {k: v for k, v in opts.items()},
        "stats": stats, "status": status, "complete": complete,
        "first_layer": first_layer, "n_routes": len(routes),
        "routes": routes, "goal_met": bool(goal_states),
    }