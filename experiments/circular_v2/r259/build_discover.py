"""Pool-level tactic discovery wrapper (split from build_core)."""
from . import extra_planner as XP, tactic_discover as TD, universe as UN
from .discover_target import discover_target  # noqa


def discover_pool(index, target=None, seed=259, max_starts=24, max_plans=6,
                  max_verify=24, max_universe=48, time_limit=90.0,
                  extra_targets=None, extra_max_verify=12):
    tactics, failed, stats = [], [], {}
    if target is not None:
        res = discover_target(index, int(target), max_starts=max_starts,
                                 max_verify=max_verify,
                                 time_limit=time_limit, seed=seed)
        tactics += res.get("verified") or []
        failed += res.get("failed") or []
        stats["target"] = res.get("stats")
        stats["target_cid"] = int(target)
        stats["enablers"] = res.get("enablers")
    else:
        res = TD.discover(index, max_starts=max_starts, max_plans=max_plans,
                          max_verify=max_verify, max_universe=max_universe,
                          time_limit=time_limit, seed=seed)
        tactics += res.get("verified") or []
        failed += res.get("failed") or []
        stats["discover"] = res.get("stats")
    if target is None or int(target) in index._mainset:
        ex_targets = extra_targets
        if ex_targets is None:
            if len(index.extra) <= 10:
                ex_targets = list(index.extra)
            else:
                ex_targets = sorted(
                    index.extra, key=lambda c: UN._h(index.name, "ex", c))[:8]
        ex = XP.discover_extra(index, targets=ex_targets,
                               max_verify=extra_max_verify, seed=seed,
                               pool_extra=index.extra)
        tactics += ex.get("verified") or []
        stats["extra"] = ex.get("targets")
        stats["extra_attempts"] = ex.get("n_attempts")
    seen, uniq = set(), []
    for t in tactics:
        if t["id"] not in seen:
            seen.add(t["id"])
            uniq.append(t)
    return {"tactics": uniq, "failed": failed, "stats": stats}
