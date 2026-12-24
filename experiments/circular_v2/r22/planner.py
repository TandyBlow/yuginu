"""Best-first hypergraph planner over local-tactic resource edges."""
import heapq
from .planner_helpers import (_edges_from, _grave_req, _plan_provenance, _potential_atk, _progress, _quick_ok)
import time

from .graph import build_resource_graph
from . import card_meta as CM
from .plan_apply import apply_edge
from .plan_state import (field_attack, goal_met, state_key, state_summary,
                         _patterns_match, grave_extra_type_count,
                         profile_battle_atk)




def plan_to_goal(initial_state, goal, graph, max_depth=5, max_nodes=300,
                 time_limit=1.2, min_steps=1, require_cross_trajectory=False,
                 avoid_tactic_ids=None, allowed_tactic_ids=None,
                 edge_filter=None, allow_non_idle=False,
                 attack_profile=None):
    t0 = time.perf_counter()
    edges = _edges_from(graph)
    avoid = set(avoid_tactic_ids or [])
    allowed = set(allowed_tactic_ids) if allowed_tactic_ids is not None \
        else None
    edges = [e for e in edges if e.get("id") not in avoid and
             (allowed is None or e.get("id") in allowed) and
             (allow_non_idle or e.get("root_safe") is not False) and
             (edge_filter is None or edge_filter(e))]
    out = {
        "ok": False, "goal": goal, "steps": [], "nodes_explored": 0,
        "elapsed": 0.0, "failure": None,
    }
    if goal_met(initial_state, goal, attack_profile) and min_steps <= 0 and \
            not require_cross_trajectory:
        out.update({"ok": True, "steps": [], "depth": 0,
                    "predicted_state": state_summary(initial_state,
                                                     attack_profile),
                    "provenance": _plan_provenance([])})
        return out
    start_key = state_key(initial_state)
    visited = {start_key: 0}
    sp0 = _progress(initial_state, goal, attack_profile)
    heap = [(-sp0, 0, 0, start_key, initial_state, [])]
    counter = 1
    while heap:
        if stats_exceeded := (time.perf_counter() - t0 > time_limit):
            out["failure"] = "time_limit"
            break
        if out["nodes_explored"] >= max_nodes:
            out["failure"] = "node_budget"
            break
        _, depth, _, key, st, steps = heapq.heappop(heap)
        out["nodes_explored"] += 1
        if depth > 0 and goal_met(st, goal, attack_profile) and \
                len(steps) >= min_steps:
            prov = _plan_provenance(steps)
            if require_cross_trajectory and \
                    not prov["must_be_cross_trajectory"]:
                continue
            out.update({
                "ok": True, "steps": steps, "depth": len(steps),
                "predicted_state": state_summary(st, attack_profile),
                "provenance": prov,
                "elapsed": round(time.perf_counter() - t0, 4),
            })
            return out
        if depth >= max_depth:
            continue
        for edge in edges:
            if out["nodes_explored"] >= max_nodes:
                break
            if not _quick_ok(edge, st):
                continue
            variants = apply_edge(edge, st)
            for var in variants:
                ns = var["state"]
                nk = state_key(ns)
                nd = depth + 1
                if nk in visited and visited[nk] <= nd:
                    continue
                visited[nk] = nd
                step = {
                    "tactic_id": edge["id"],
                    "stage": edge.get("stage") or [],
                    "ops": edge.get("ops") or [],
                    "inputs": var["binding"]["inputs"],
                    "outputs": var["binding"]["outputs"],
                    "binding": var["binding"],
                    "support": edge.get("support") or [],
                    "source": edge.get("source") or {},
                    "n_win_sources": edge.get("n_win_sources", 0),
                    "n_fail_sources": edge.get("n_fail_sources", 0),
                    "restrictions": edge.get("restrictions") or [],
                    "conservation": edge.get("conservation") or {},
                }
                nsteps = steps + [step]
                if goal_met(ns, goal, attack_profile) and \
                        len(nsteps) >= min_steps:
                    prov = _plan_provenance(nsteps)
                    if not require_cross_trajectory or \
                            prov["must_be_cross_trajectory"]:
                        out.update({
                            "ok": True, "steps": nsteps,
                            "depth": len(nsteps),
                            "predicted_state": state_summary(
                                ns, attack_profile),
                            "provenance": prov,
                            "nodes_explored": out["nodes_explored"],
                            "elapsed": round(time.perf_counter() - t0, 4),
                        })
                        return out
                if nd < max_depth:
                    sc = _progress(ns, goal, attack_profile) - 0.05 * nd
                    hp = (-sc, nd, counter, nk, ns, nsteps)
                    counter += 1
                    heapq.heappush(heap, hp)
    if not out["failure"]:
        out["failure"] = "exhausted"
    out["elapsed"] = round(time.perf_counter() - t0, 4)
    return out
