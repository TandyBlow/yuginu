"""Goal-directed abstract planner over semantic card operators."""
import heapq
import time
from collections import Counter

from .plan_ops import (generate_ops, init_state, state_key)
from .semantics import SemanticIndex


def normalize_goals(goals):
    out = {"field": [], "faceup_szone": [], "hand": []}
    if isinstance(goals, dict):
        for k, v in goals.items():
            if k in ("field", "faceup_szone", "hand"):
                out[k] = [int(x) for x in v]
            elif k == "faceup_backrow":
                out["faceup_szone"].extend(int(x) for x in v)
    return out


def goal_status(state, goals):
    field_codes = {v["code"] for v in state["field"].values()}
    szone_codes = set(state["szone"].values())
    left = []
    for c in goals.get("field", ()):
        if c not in field_codes:
            left.append(("field", c))
    for c in goals.get("faceup_szone", ()):
        if c not in szone_codes:
            left.append(("faceup_szone", c))
    for c in goals.get("hand", ()):
        if state["hand"][c] <= 0:
            left.append(("hand", c))
    return left


def required_codes(spec, goals):
    codes = set(spec.get("hand", ())) | set(spec.get("deck", ())) | \
        set(spec.get("extra", ()))
    for vals in goals.values():
        codes.update(vals)
    return codes


def plan_goal(spec, goals, index=None, max_expansions=30000,
              time_limit=20.0, max_depth=50):
    goals = normalize_goals(goals)
    index = index or SemanticIndex()
    codes = required_codes(spec, goals)
    facts = index.load_all(codes)
    start = init_state(spec)
    t0 = time.perf_counter()
    seq = 0
    h0 = len(goal_status(start, goals))
    heap = [(h0, 0, seq, start, [])]
    visited = {state_key(start)}
    expansions = 0
    best = start
    best_h = h0
    while heap and expansions < max_expansions:
        if time.perf_counter() - t0 > time_limit:
            break
        h, depth, _, state, steps = heapq.heappop(heap)
        left = goal_status(state, goals)
        if not left:
            return {
                "found": True, "plan": steps, "final_state": state,
                "expansions": expansions,
                "elapsed_sec": round(time.perf_counter() - t0, 4),
                "visited": len(visited), "goal_left": [],
            }
        if depth >= max_depth:
            continue
        expansions += 1
        for ns, step in generate_ops(state, facts):
            key = state_key(ns)
            if key in visited:
                continue
            visited.add(key)
            left2 = goal_status(ns, goals)
            h2 = len(left2)
            if h2 < best_h:
                best_h, best = h2, ns
            seq += 1
            heapq.heappush(heap, (h2, depth + 1, seq, ns, steps + [step]))
    left = goal_status(best, goals)
    return {
        "found": False, "plan": [], "final_state": best,
        "expansions": expansions,
        "elapsed_sec": round(time.perf_counter() - t0, 4),
        "visited": len(visited), "goal_left": left,
    }
