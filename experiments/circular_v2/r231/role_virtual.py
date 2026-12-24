"""Virtual body construction and hand-supply partner selection."""
from experiments.circular_v2.r23 import identity as ID

from . import patches
from . import static_roles as SR


def _virtual_body_from_filter(filt):
    import json
    import zlib
    if not isinstance(filt, dict):
        return None
    for k in ("setcards", "codes", "not_codes", "negated"):
        if filt.get(k):
            return None
    if any(filt.get(k) is not None for k in (
            "rank_min", "rank_max", "rank_eq", "link_min", "link_max",
            "link_eq")):
        return None
    tg = filt.get("type_groups") or []
    masks = 0
    for g in tg:
        masks |= int(g.get("mask") or 0)
    if masks and not (masks & (ID.TYPE_MONSTER | ID.TYPE_EFFECT |
                               ID.TYPE_NORMAL)):
        return None
    t = ID.TYPE_MONSTER
    if masks & ID.TYPE_NORMAL:
        t |= ID.TYPE_NORMAL
    else:
        t |= ID.TYPE_EFFECT
    if (masks & ID.TYPE_TUNER) or filt.get("tuner") is True:
        t |= ID.TYPE_TUNER
    if filt.get("tuner") is False:
        t &= ~ID.TYPE_TUNER
    race_id = 0
    for g in filt.get("race_groups") or []:
        bits = int(g.get("bits") or 0)
        if bits and not (bits & (bits - 1)):
            race_id = bits
            break
        if bits:
            return None
    attr_id = 0
    for g in filt.get("attr_groups") or []:
        bits = int(g.get("bits") or 0)
        if bits and not (bits & (bits - 1)):
            attr_id = bits
            break
        if bits:
            return None
    lv = filt.get("level_eq") or filt.get("level_min") or 4
    if filt.get("level_max") is not None:
        lv = min(lv, int(filt["level_max"]))
    atk = filt.get("attack_eq") or filt.get("attack_min") or 1800
    if filt.get("attack_max") is not None:
        atk = min(int(atk), int(filt["attack_max"]))
    atk = max(0, min(int(atk), 3000))
    vid = -300000 - (zlib.crc32(json.dumps(
        filt, sort_keys=True, default=str).encode("utf-8")) % 100000)
    overlay = {"type": t, "atk_raw": atk, "def_raw": 1000,
               "level_raw": int(lv), "race_id": race_id,
               "attr_id": attr_id, "setcode": 0,
               "name": "虚拟条件怪兽", "desc": ""}
    ID.register_virtual(vid, 0, overlay, desc="",
                        name="虚拟条件怪兽")
    return vid


def _hand_supply_partner(cid, partners):
    cs = patches._semantics(cid)
    filts = []
    for e in cs.get("effects") or ():
        for s in e.get("supplies") or ():
            if s.get("kind") in ("summon", "self_summon") and \
                    "hand" in (s.get("zones") or []):
                f = s.get("filter") or {}
                if SR._filt_specific(f):
                    filts.append(f)
    for c in partners:
        ident = ID.identity(c)
        if not ident["flags"].get("monster"):
            continue
        if not filts or any(ID.match_filter(ident, f) for f in filts):
            return c
    return partners[0] if partners else None


def _simple_mzone_filter(cid):
    cs = patches._semantics(cid)
    for e in cs.get("effects") or ():
        for d in e.get("demands") or ():
            alts = [d]
            if d.get("kind") == "cost_any":
                alts = list(d.get("alternatives") or ())
            for dd in alts:
                if dd.get("kind") not in ("have_zone", "target_zone",
                                          "consume_zone"):
                    continue
                if not any(z in ("mzone", "emz")
                           for z in (dd.get("zones") or [])):
                    continue
                f = dd.get("filter") or {}
                if _virtual_body_from_filter(f) is not None:
                    return f
    return None
