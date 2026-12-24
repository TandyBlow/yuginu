"""Arena-checkpoint branching for R16 search (backend=arena only)."""
from ..replay import make_entry
from .search_core import (FOUND, FAIL, BUDGET, UNSUPPORTED, ERROR,
                          lite_entry, _do)


def branch_checkpoint(runner, ctx, p, options, is_attacker, prefix, path,
                      depth, opp_budget, explore):
    cp = runner.save()
    try:
        results = []
        found_route = None
        for idx, (c, cost) in enumerate(options):
            if idx > 0 and ctx.budget <= 0:
                ctx.budget_exhausted = True
                results.append(BUDGET)
                break
            if idx > 0:
                runner.restore(cp)
            entry, retry = _do(runner, c, p)
            if retry:
                ctx.note_fail({"retry": p["name"], "choice": c["label"]})
                results.append(FAIL)
                if not is_attacker:
                    return FAIL, None
                continue
            res, route = explore(
                runner, ctx, prefix + [entry], path, depth + 1,
                None if opp_budget is None else max(0, opp_budget - cost),
                owned=False)
            results.append(res)
            if is_attacker:
                if res == FOUND:
                    return FOUND, route
            else:
                if res == FAIL:
                    return FAIL, None
                if res == FOUND and found_route is None:
                    found_route = route
                    if len(ctx.branch_samples) < 32:
                        ctx.branch_samples.append(
                            {"opp_choice": c["label"], "route_len": len(route)})
            if res == UNSUPPORTED and not ctx.unsupported:
                ctx.unsupported = {"prompt": p["name"]}
            if res == ERROR and not ctx.error:
                ctx.error = "child_engine_error"
        if not is_attacker:
            if ERROR in results:
                return ERROR, None
            if UNSUPPORTED in results:
                return UNSUPPORTED, None
            if BUDGET in results or ctx.budget_exhausted:
                return BUDGET, None
            if results and all(r == FOUND for r in results):
                return FOUND, found_route
            return FAIL, None
        if ERROR in results:
            return ERROR, None
        if UNSUPPORTED in results:
            return UNSUPPORTED, None
        if BUDGET in results or ctx.budget_exhausted:
            return BUDGET, None
        return FAIL, None
    finally:
        runner.pop(cp)
