"""H2 beam search over replay prefixes."""
from .engine import expand_prefix


def run_beam(ctx, root_prefix, width=None):
    width = int(width or ctx.beam_width)
    beam = [{"prefix": root_prefix, "depth": 0, "path": frozenset(),
             "first": None, "score": {"utility": 0.0}}]
    while beam:
        if ctx.budget <= 0 or ctx.budget_exhausted:
            return "BUDGET", None
        if ctx.timed_out():
            ctx.time_exhausted = True
            return "BUDGET", None
        children = []
        for node in beam:
            if ctx.budget <= 0 or ctx.timed_out():
                break
            res = expand_prefix(ctx, node["prefix"], node["depth"],
                                node["path"], node["first"])
            kind = res["kind"]
            if kind == "WIN":
                return "FOUND", res["route"]
            if kind == "BUDGET":
                return "BUDGET", None
            if kind == "UNSUPPORTED":
                return "UNSUPPORTED", None
            if kind == "ERROR":
                return "ERROR", None
            if kind == "DECISION":
                children.extend(res["children"])
        if not children:
            if ctx.budget <= 0 or ctx.time_exhausted:
                return "BUDGET", None
            return ("INCOMPLETE" if ctx.width_pruned else "PROVEN"), None
        if ctx.information_mode != "public_info":
            best = {}
            for ch in children:
                k = ch["obs_key"]
                if k not in best or (ch["score"]["utility"] >
                                     best[k]["score"]["utility"]):
                    best[k] = ch
            children = list(best.values())
        children.sort(key=lambda c: (-c["score"]["utility"], c["depth"]))
        if len(children) > width:
            ctx.width_pruned += len(children) - width
        beam = children[:width]
    if ctx.budget_exhausted or ctx.limit_hit or ctx.time_exhausted:
        return "BUDGET", None
    return ("INCOMPLETE" if ctx.width_pruned else "PROVEN"), None
