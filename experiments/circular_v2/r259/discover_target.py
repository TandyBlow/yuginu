"""Target-driven discovery entry (split from tactic_discover)."""
from . import extra_planner as XP
from .tactic_discover import _lookup, discover


def discover_target(index, target, max_starts=24, max_verify=24,
                    time_limit=90.0, seed=7):
    """Target-driven discovery: starter=target or semantic enablers."""
    from . import universe as UN2
    target = int(target)
    if target in index._extraset:
        out = XP.discover_extra(index, targets=[target], max_verify=max_verify,
                                seed=seed, pool_extra=index.extra)
        verified = list(out.get("verified") or [])
        return {"pool": index.name, "target": target, "mode": "extra",
                "extra": out, "verified": verified, "failed": [],
                "stats": {"n_verified": len(verified),
                          "n_attempts": out.get("n_attempts", 0)}}
    en = UN2.enabled_by(index, target)
    starts = [target] + [c for c, _ in en[:max_starts]
                         if int(c) not in index._extraset]
    starts = [c for i, c in enumerate(starts) if c in index._mainset and
              c not in starts[:i]]
    lookup = _lookup(index)

    def keep(uni, st, idx):
        if target not in uni and target in idx._mainset:
            uni = list(uni) + [target]
        return uni

    res = discover(index, starts=starts, max_starts=len(starts),
                   max_plans=4, max_verify=max_verify,
                   time_limit=time_limit, seed=seed, filter_fn=keep)
    # keep only tactics that actually reference the target
    def refs(t):
        text = str(t.get("plan")) + str(t.get("required_main"))
        return str(target) in text
    res["verified"] = [t for t in res["verified"] if refs(t)]
    res["failed"] = [t for t in res["failed"] if refs(t)]
    res["target"] = target
    res["enablers"] = [{"cid": int(c), "op": op} for c, op in en[:max_starts]]
    res["stats"]["n_verified"] = len(res["verified"])
    return res
