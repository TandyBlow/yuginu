"""Per-pool tactic database: discovery, merge, dedupe and persistence."""
import time

from . import discover_main as DM, discover_xyz as DX
from . import paths as P, tactics as TA

DEFAULTS = {"target_ks": (2,), "target_budget": {2: 120000},
            "target_caps": {2: 60}, "target_verify": 12,
            "gen_budget": 2500, "gen_cap": 2, "gen_verify": 1,
            "gen_matsets": 80, "gen_time": 20,
            "main_starts": 35, "main_plans": 2, "main_verify": 35,
            "main_time": 60}


def _merge(tactics, new):
    seen = {t.get("id") for t in tactics}
    added = []
    for t in new:
        if t.get("id") and t["id"] not in seen:
            seen.add(t["id"])
            tactics.append(t)
            added.append(t["id"])
    return added


def discover_pool(pool, target=None, granted=None, generic=True, main=True,
                  include_target=True, cfg=None):
    c = dict(DEFAULTS)
    if cfg:
        c.update(cfg)
    t0 = time.time()
    out = {"schema": "r256_tactics_v1", "pool": pool.get("name"),
           "target_spec": {"target": target, "granted_by": granted},
           "target": None, "generic": None, "main": None, "tactics": []}
    if include_target and target is not None and granted is not None:
        tgt = DX.discover_target(pool, target, granted, ks=c["target_ks"],
                                 budgets=c["target_budget"],
                                 caps=c["target_caps"],
                                 max_verify=c["target_verify"])
        out["target"] = tgt
        _merge(out["tactics"], tgt.get("verified") or [])
    if generic:
        gen = DX.discover_generic(
            pool, budget=c["gen_budget"], cap=c["gen_cap"],
            max_verify=c["gen_verify"], max_material_sets=c["gen_matsets"],
            per_target_time=c["gen_time"])
        out["generic"] = gen
        _merge(out["tactics"], gen.get("verified") or [])
    if main:
        mn = DM.discover(pool, max_starts=c["main_starts"],
                         max_plans=c["main_plans"],
                         max_verify=c["main_verify"],
                         time_limit=c["main_time"])
        out["main"] = mn
        _merge(out["tactics"], mn.get("verified") or [])
    out["n_tactics"] = len(out["tactics"])
    out["elapsed_s"] = round(time.time() - t0, 2)
    return out


def ensure(pool, target=None, granted=None, force=False, cfg=None,
           extra_discovery=True):
    name = pool.get("name") or "custom"
    p = P.OUT / "tactics" / ("%s.json" % name)
    db = P.read_json(p) if p.exists() and not force else None
    if db is not None:
        tactics = db.get("tactics") or []
        need_target = target is not None and granted is not None and \
            not any((t.get("goal") or {}).get("target") == int(target)
                    for t in tactics)
        if need_target:
            tgt = DX.discover_target(pool, target, granted, ks=(2,),
                                     budgets={2: 120000}, caps={2: 60},
                                     max_verify=12)
            db["target"] = db.get("target") or tgt
            _merge(tactics, tgt.get("verified") or [])
            db["tactics"] = tactics
            db["n_tactics"] = len(tactics)
            P.write_json(p, db)
        return db
    db = discover_pool(pool, target=target, granted=granted,
                       generic=extra_discovery, main=extra_discovery,
                       cfg=cfg)
    P.ensure(p.parent)
    P.write_json(p, db)
    return db


def save_tactics(pool, db, suffix=None):
    name = pool.get("name") or "custom"
    nm = name + (("_" + suffix) if suffix else "")
    p = P.OUT / "tactics" / ("%s.json" % nm)
    P.ensure(p.parent)
    P.write_json(p, db)
    return p
