"""Abstract planners: R7-style greedy best-first and standard A* with best_g."""
import heapq
import time
from collections import Counter

from .actions import generate_ops
from .core import normalize_goal, semantic_scope
from .heuristics import build_heuristic
from .state import init_state, state_key

BIG_F = 10 ** 12


def state_goal_missing(state, goal):
    g = normalize_goal(goal)
    left = []
    field_c = Counter(int(v["code"]) for v in state["field"].values())
    sz_f = Counter(int(v["code"]) for v in state["szone"].values()
                   if v.get("faceup", True))
    sz_s = Counter(int(v["code"]) for v in state["szone"].values()
                   if not v.get("faceup", True))
    hand_c = Counter(int(c) for c, n in state["hand"].items() for _ in range(n))
    for loc, avail in (("field", field_c), ("faceup_szone", sz_f),
                       ("set_szone", sz_s), ("hand", hand_c)):
        req = Counter(g[loc])
        for code, need in sorted(req.items()):
            if avail[code] < need:
                left.extend([(loc, code)] * (need - avail[code]))
    return left


def state_goal_holds(state, goal):
    g = normalize_goal(goal)
    if not (g["field"] or g["faceup_szone"] or g["set_szone"] or g["hand"]):
        return False
    return not state_goal_missing(state, g)


def plan_search(spec, goals, source=None, algorithm="astar", heuristic="h_add",
                facts=None, constraints=None, max_expansions=3000,
                time_limit=30.0, max_depth=60, forbidden=None,
                step_cost=None, goal_predicate=None, initial_state=None):
    if forbidden is None:
        forbidden = frozenset(int(c) for c in (spec.get("forbidden") or ()))
    if facts is None:
        facts = source.load_all(semantic_scope(spec))
    t0 = time.perf_counter()
    init = initial_state if initial_state is not None else init_state(spec)
    hfn = build_heuristic(heuristic, facts, goals, spec)
    cost_default = float(step_cost if step_cost is not None else 1.0)
    if goal_predicate is not None:
        is_goal = lambda s: bool(goal_predicate(s))
    else:
        is_goal = lambda s: state_goal_holds(s, goals)
    # node: (key, parent, depth, step, g, state)
    nodes = [(state_key(init), None, 0, None, 0.0, init)]
    stats = {
        "algorithm": algorithm, "heuristic": heuristic,
        "label": _label(algorithm, heuristic),
        "expansions": 0, "generated": 0, "solved": False,
        "plan_length": 0, "plan_cost": 0.0, "abstract_seconds": 0.0,
        "stop_reason": None, "heuristic_info": hfn.info(),
        "initial_h": None, "final_h": None, "best_h": None,
        "reopened_lower_g": 0, "stale_skipped": 0,
    }
    if is_goal(init):
        stats.update(solved=True, abstract_seconds=time.perf_counter() - t0,
                     initial_h=0.0, final_h=0.0, best_h=0.0,
                     stop_reason="goal")
        return {"solved": True, "plan": [], "stats": stats,
                "final_state": init}
    h0 = float(hfn(init))
    stats["initial_h"] = h0
    stats["best_h"] = h0
    best_g = {nodes[0][0]: 0.0}
    heap = [(h0, 0, 0)] if algorithm == "greedy" else [(h0, 0.0, 0)]
    while heap:
        if time.perf_counter() - t0 > time_limit:
            stats["stop_reason"] = "time_limit"
            break
        if stats["expansions"] >= max_expansions:
            stats["stop_reason"] = "expansion_limit"
            break
        if algorithm == "greedy":
            _h, _d, nid = heapq.heappop(heap)
            key, _p, depth, _s, gval, state = nodes[nid]
            if best_g.get(key, BIG_F) < gval - 1e-12:
                stats["stale_skipped"] += 1
                continue
        else:
            _f, gval, nid = heapq.heappop(heap)
            key, _p, depth, _s, _g, state = nodes[nid]
            if gval > best_g.get(key, BIG_F) + 1e-12:
                stats["stale_skipped"] += 1
                continue
        if depth > max_depth:
            stats["stop_reason"] = "max_depth"
            break
        stats["expansions"] += 1
        if is_goal(state):
            plan = _path(nodes, nid)
            stats.update(solved=True, plan_length=len(plan),
                         plan_cost=round(gval, 4), final_h=float(hfn(state)),
                         abstract_seconds=time.perf_counter() - t0,
                         stop_reason="goal")
            return {"solved": True, "plan": plan, "stats": stats,
                    "final_state": state}
        for ns, step in generate_ops(state, facts, constraints=constraints,
                                     forbidden=forbidden):
            stats["generated"] += 1
            if depth + 1 > max_depth:
                continue
            ng = gval + cost_default
            nk = state_key(ns)
            if algorithm == "greedy":
                if nk in best_g:
                    continue
                nodes.append((nk, nid, depth + 1, step, ng, ns))
                best_g[nk] = ng
                nh = float(hfn(ns))
                if nh < stats["best_h"]:
                    stats["best_h"] = nh
                heapq.heappush(heap, (nh, depth + 1, len(nodes) - 1))
            else:
                old = best_g.get(nk)
                if old is not None and ng >= old - 1e-12:
                    continue
                if old is not None:
                    stats["reopened_lower_g"] += 1
                nodes.append((nk, nid, depth + 1, step, ng, ns))
                best_g[nk] = ng
                nh = float(hfn(ns))
                if nh < stats["best_h"]:
                    stats["best_h"] = nh
                heapq.heappush(heap, (ng + nh, ng, len(nodes) - 1))
    if stats["stop_reason"] is None:
        stats["stop_reason"] = "frontier_exhausted"
    stats["abstract_seconds"] = time.perf_counter() - t0
    return {"solved": False, "plan": [], "stats": stats, "final_state": None}


def _label(algorithm, heuristic):
    if algorithm == "greedy":
        return "greedy_best_first_goal_count"
    return f"astar_{heuristic}"


def _path(nodes, nid):
    steps = []
    while nid is not None:
        _key, parent, _depth, step, _g, _state = nodes[nid]
        if step is not None:
            steps.append(step)
        nid = parent
    steps.reverse()
    return steps
