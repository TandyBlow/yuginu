"""Pool isolation patches: keep planner support lookup inside the pool."""
from . import poolindex as PI


def patch_support(index):
    """Replace r255 support lookup with pool-only, ID-order lookup."""
    from experiments.circular_v2.r255 import support_index as SI
    if getattr(SI.first_support, "_r259_pool", None) == index.name:
        return index

    def first_support(flt, exclude=(), limit=2, zone="DECK"):
        if not flt:
            return []
        ex = set(int(x) for x in exclude or ())
        z = str(zone or "DECK").upper()
        extra = z in ("EXTRA", "EDECK")
        cids = index.query(flt, extra=extra, main=not extra)
        cids = [c for c in cids if c not in ex]
        return cids[:int(limit)] if limit else cids

    first_support._r259_pool = index.name
    SI.first_support = first_support
    return index


def patch_planner_limits(target_cap=24, allow_support=True):
    """Relax r255 selection truncation for discovery runs (no hidden cap)."""
    from experiments.circular_v2.r255 import plan_moves_util as U
    if getattr(U._sel, "_r259_patched", False):
        return
    orig = U._sel

    def _sel(st, zones, flt, act_cid, opts, open_hand=False):
        o = dict(opts)
        o.setdefault("target_cap", target_cap)
        o.setdefault("allow_support", allow_support)
        return orig(st, zones, flt, act_cid, o, open_hand=open_hand)

    _sel._r259_patched = True
    _sel._orig = orig
    U._sel = _sel
