"""Equip-card state helpers: 'treated as Equip Spell' moves and pruning."""
from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r251 import filters as F

_TYPE_EQUIP = 0x40000
_TYPE_SPELL = 0x2


def equips(st):
    return list(((st.get("flags") or {}).get("equips")) or [])


def is_equipped(st, cid):
    cid = int(cid)
    return any(int(e.get("equip")) == cid for e in equips(st))


def equip_targets(st, cid):
    cid = int(cid)
    return [int(e.get("target")) for e in equips(st)
            if int(e.get("equip")) == cid]


def _equip_meta(cid):
    meta = dict(C.meta(int(cid)))
    t = int(meta.get("type") or 0)
    meta["type"] = (t & ~0x1 & ~0xFFFFFF) | _TYPE_SPELL | _TYPE_EQUIP
    meta["type"] = (t & ~0x1 & ~(0x40 | 0x2000 | 0x800000 | 0x4000000)) | \
        _TYPE_SPELL | _TYPE_EQUIP
    return meta


def equip_filter_match(cid, flt):
    try:
        return F.match(_equip_meta(int(cid)), flt or {})
    except Exception:
        return False


def match_zone(st, zone, cid, flt):
    """Zone-aware filter match: equipped cards in szone are Equip Spells."""
    from .semantics import filter_match
    if zone == "szone" and is_equipped(st, cid):
        return equip_filter_match(cid, flt) or filter_match(cid, flt)
    return filter_match(cid, flt)


def prune_overlay(st):
    mats = (st.get("flags") or {}).get("xyz_mats")
    if not mats:
        return st
    for key in list(mats):
        if int(st["field"].get(int(key), 0)) > 0:
            continue
        for mc in mats.pop(key) or ():
            st["grave"][int(mc)] += 1
    return st


def prune_equips(st):
    prune_overlay(st)
    eqs = (st.get("flags") or {}).get("equips")
    if not eqs:
        return st
    keep = []
    for e in eqs:
        ec, tg = int(e.get("equip")), int(e.get("target"))
        if int(st["szone"].get(ec, 0)) <= 0:
            continue
        if int(st["field"].get(tg, 0)) <= 0:
            # equipped monster left the field: the equip card is destroyed
            st["szone"][ec] -= 1
            if st["szone"][ec] <= 0:
                st["szone"].pop(ec, None)
            st["grave"][ec] += 1
            continue
        keep.append(e)
    st["flags"]["equips"] = keep
    return st
