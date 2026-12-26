"""Formal solver patches over r2510 modules (no card-value heuristics)."""
import functools

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r2510 import extra as EX
from experiments.circular_v2.r2510 import forward_cost_util as FCU
from experiments.circular_v2.r2510 import forward_costs as FC
from experiments.circular_v2.r2510 import forward_extra as FE
from experiments.circular_v2.r2510 import forward_fusion as FF
from experiments.circular_v2.r2510 import forward_move_common as FMC
from experiments.circular_v2.r2510 import forward_move_ops as FMO
from experiments.circular_v2.r2510 import forward_move_special as FMS
from experiments.circular_v2.r2510 import forward_moves as FM
from experiments.circular_v2.r2510 import forward_rules as FR

MAX = 10 ** 9

FORMAL_CAPS = {
    "search_cap": MAX, "target_cap": MAX, "dump_cap": MAX,
    "summon_cap": MAX, "discard_choice_cap": MAX,
    "fusion_target_cap": MAX, "fusion_result_cap": MAX,
    "combo_cap": MAX, "extra_link_cap": MAX,
    "move_result_cap": MAX, "move_branch_cap": MAX,
    "cost_option_cap": MAX, "cost_choice_cap": MAX,
}

_PATCHED = False


def formal_opts(**over):
    o = {
        "allow_extra": True, "allow_external": False,
        "allow_generic_slots": True, "allow_new_slots": True,
        "max_opening": 2, "no_heuristics": True,
    }
    o.update(FORMAL_CAPS)
    o.update(over)
    return o


def enumerate_targets(pool, flt, st, opts, zone="DECK", cap=None, exclude=(),
                      monster_only=False):
    """Deterministic complete candidate enumeration (no score, no dedup)."""
    excl = {int(x) for x in exclude or ()}
    allowed = opts.get("_allowed_cids")
    allowed = {int(x) for x in allowed} if allowed else None
    allc = [int(c) for c in pool.query(flt or {}, zone=zone)
            if int(c) not in excl and
            (allowed is None or int(c) in allowed) and
            (not monster_only or C.is_monster(c))]
    rows = sorted(set(allc))
    capv = cap if cap is not None else opts.get("target_cap", 10)
    try:
        capv = int(capv)
    except Exception:
        capv = 10
    chosen = rows if capv <= 0 else rows[:capv]
    return {"all": allc, "chosen": chosen, "n_total": len(allc),
            "truncated": max(0, len(allc) - len(chosen))}


def _pick_from_zone_plain(st, pool, flt, zone, cid, act, opts, limit=4):
    from experiments.circular_v2.r2510 import state as ST
    z = ST.ZONE_NAMES.get(str(zone).upper(), str(zone).lower())
    if z not in ST.ZONES:
        return []
    excl = FCU._excl_self(act, cid, flt)
    got = ST.matching_in(st, z, flt or {}, exclude=excl)
    cids = sorted(v for k, v in got if k == "cid")
    syms = [st["symbolic"][z][v] for k, v in got if k == "sym"]
    out = []
    for c in cids:
        out.append({"cid": c, "zone": z, "sym": False, "filter": flt or {}})
        if limit and len(out) >= limit:
            break
    for e in syms:
        ef = e.get("filter") or {}
        out.append({"cid": None, "zone": z, "sym": True, "entity": e,
                    "filter": ef,
                    "bind": flt if (not ef and flt) else None})
        if limit and len(out) >= limit + 2:
            break
    return out


_ORIG = {}


def patch_formal():
    """Install deterministic, non-scoring patches used by r25101 only."""
    global _PATCHED
    if _PATCHED:
        return
    attrs = ((FMC, "useful_score"), (FM, "useful_score"),
             (FF, "useful_score"), (FMO, "candidate_targets"),
             (FMS, "candidate_targets"), (FMC, "candidate_targets"),
             (FCU, "_pick_from_zone"), (FC, "_pick_from_zone"))
    for mod, name in attrs:
        _ORIG.setdefault((id(mod), name), getattr(mod, name))
    zero = lambda pool, cid: 0
    FMC.useful_score = zero
    FM.useful_score = zero
    FF.useful_score = zero
    FMO.candidate_targets = enumerate_targets
    FMS.candidate_targets = enumerate_targets
    FMC.candidate_targets = enumerate_targets
    FCU._pick_from_zone = _pick_from_zone_plain
    FC._pick_from_zone = _pick_from_zone_plain
    for name in ("parse_link_desc", "_desc_link_req", "summon_blocked"):
        fn = getattr(EX, name)
        if not hasattr(fn, "cache_info"):
            setattr(EX, name, functools.lru_cache(maxsize=None)(fn))
    _PATCHED = True


def unpatch_formal():
    """Restore native r2510 functions for ablation/audit isolation."""
    global _PATCHED
    if not _PATCHED:
        return
    for (mid, name), fn in list(_ORIG.items()):
        for mod in (FMC, FM, FF, FMO, FMS, FCU, FC):
            if id(mod) == mid:
                setattr(mod, name, fn)
                break
    _PATCHED = False


def is_patched():
    return _PATCHED
