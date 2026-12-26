"""Per-pool parallel semantics extraction with disk cache and planner patching."""
import multiprocessing as mp
import os

from . import paths as P


def _extract_one(cid):
    from experiments.circular_v2.r255 import semantics as SM
    try:
        acts = SM.card_actions(int(cid))
        return int(cid), [dict(a) for a in acts], None
    except Exception as exc:
        return int(cid), [], type(exc).__name__ + ":" + str(exc)


def _can_spawn():
    import sys
    main = sys.modules.get("__main__")
    f = getattr(main, "__file__", None)
    return bool(f) and not str(f).startswith("<")


def _global_path():
    return P.CACHE / "sem_cards.json"


def _load_global():
    p = _global_path()
    if p.exists():
        try:
            return P.read_json(p).get("cards") or {}
        except Exception:
            return {}
    return {}


def ensure(pool_name, cids, force=False, workers=0):
    """Extract r255 normalized actions for every cid; cache to disk."""
    cids = sorted(int(c) for c in cids)
    path = P.CACHE / ("sem_%s.json" % pool_name)
    if path.exists() and not force:
        doc = P.read_json(path)
        if doc.get("cids") == cids:
            return doc
    g = _load_global()
    missing = cids if force else [c for c in cids if str(c) not in g]
    errors = {}
    if missing:
        workers = int(workers or min(16, os.cpu_count() or 1))
        if workers <= 1 or not _can_spawn():
            rows = [_extract_one(c) for c in missing]
        else:
            with mp.Pool(workers) as pool:
                rows = pool.map(_extract_one, missing, chunksize=2)
        for cid, acts, err in rows:
            if err:
                errors[str(cid)] = err
            g[str(cid)] = acts
        P.write_json(_global_path(), {"schema": "r259_sem_global_v1",
                                      "cards": g})
    cards = {str(c): g.get(str(c), []) for c in cids}
    doc = {"schema": "r259_sem_v1", "pool": pool_name, "cids": cids,
           "cards": cards, "errors": errors}
    P.write_json(path, doc)
    return doc


def load(pool_name):
    path = P.CACHE / ("sem_%s.json" % pool_name)
    return P.read_json(path) if path.exists() else None


def install(pool_name):
    """Patch r255 semantics.card_actions to serve cached actions."""
    doc = load(pool_name)
    if doc is None:
        raise FileNotFoundError("sem cache missing: %s" % pool_name)
    actions = doc["cards"]
    from experiments.circular_v2.r255 import semantics as SM
    if getattr(SM.card_actions, "_r259_cache", None) == pool_name:
        return doc
    orig = SM.card_actions

    def cached(cid):
        v = actions.get(str(int(cid)))
        if v is None:
            return orig(cid)
        return tuple(v)

    cached._r259_cache = pool_name
    cached._r259_orig = orig
    SM.card_actions = cached
    return doc


def actions_of(pool_name, cid):
    doc = load(pool_name) or {}
    v = (doc.get("cards") or {}).get(str(int(cid)))
    if v is not None:
        return v
    g = _load_global()
    if str(int(cid)) in g:
        return g[str(int(cid))]
    from experiments.circular_v2.r255 import semantics as SM
    return [dict(a) for a in SM.card_actions(int(cid))]
