"""Recompute has_impact/aggregates from cached env probe branch details."""
from experiments.circular_v2.r258 import env_probe_util as U
from experiments.circular_v2.r258 import paths as P


def recompute_env(env):
    path = P.OUT / "cache" / ("env_probe_%s.json" % env)
    doc = P.read_json(path)
    stats = {}
    for cid, detail in (doc.get("branch_detail") or {}).items():
        for rec in detail.get("samples") or ():
            if rec.get("outcome"):
                rec["has_impact"] = U.has_impact(rec)
        stats[cid] = U.aggregate_card(detail)
    doc["branch_cards"] = stats
    P.write_json(path, doc)
    return doc


def recompute_all(envs=("yaosheng", "zhanji")):
    out = {}
    for env in envs:
        path = P.OUT / "cache" / ("env_probe_%s.json" % env)
        if path.exists():
            out[env] = recompute_env(env)
    return out
