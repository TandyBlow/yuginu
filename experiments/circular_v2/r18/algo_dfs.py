"""H0 raw DFS and H1 improved DFS over the replay expander."""
from .engine import expand_prefix


def run_dfs(ctx, root_prefix, improved=False):
    stack = [(root_prefix, 0, frozenset(), None)]
    while stack:
        if ctx.budget <= 0 or ctx.budget_exhausted:
            return "BUDGET", None
        if ctx.timed_out():
            ctx.time_exhausted = True
            return "BUDGET", None
        prefix, depth, path, first = stack.pop()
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
        children = list(res["children"])
        if not improved:
            children.reverse()
        for ch in reversed(children):
            stack.append((ch["prefix"], ch["depth"], ch["path"], ch["first"]))
    if ctx.budget_exhausted or ctx.limit_hit or ctx.time_exhausted:
        return "BUDGET", None
    return "PROVEN", None
