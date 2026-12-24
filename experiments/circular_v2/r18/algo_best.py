"""H3 best-first/A* (non-admissible) and H5 plan-guided best-first."""
import heapq

from .engine import expand_prefix


def run_best_first(ctx, root_prefix, use_plan=False):
    seq = 0
    frontier = [(0.0, 0, seq, root_prefix, 0, frozenset(), None)]
    while frontier:
        if ctx.budget <= 0 or ctx.budget_exhausted:
            return "BUDGET", None
        if ctx.timed_out():
            ctx.time_exhausted = True
            return "BUDGET", None
        _, _, _, prefix, depth, path, first = heapq.heappop(frontier)
        res = expand_prefix(ctx, prefix, depth, path, first)
        kind = res["kind"]
        if kind == "WIN":
            return "FOUND", res["route"]
        if kind == "BUDGET":
            return "BUDGET", None
        if kind == "UNSUPPORTED":
            return "UNSUPPORTED", None
        if kind == "ERROR":
            return "ERROR", None
        if kind == "FAIL":
            continue
        for ch in res["children"]:
            seq += 1
            h = ch["score"]["utility"]
            if use_plan:
                h += ch["score"].get("plan_bonus", 0.0)
            heapq.heappush(frontier, (-h, ch["depth"], seq, ch["prefix"],
                                      ch["depth"], ch["path"], ch["first"]))
    if ctx.budget_exhausted or ctx.limit_hit or ctx.time_exhausted:
        return "BUDGET", None
    return "PROVEN", None
