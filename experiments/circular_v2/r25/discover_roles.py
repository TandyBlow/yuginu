"""Generic card roles derived from V2 capabilities and card metadata."""
import sqlite3
from functools import lru_cache

from . import cap_cache as CC
from . import model as M
from . import v2_db as DB

_META = None

ZONE_MAP = {
    "search_deck": ("deck", "hand"),
    "summon_deck": ("deck", "field"),
    "revive_gy": ("grave", "field"),
    "place_from_deck": ("deck", "backrow"),
}
EXTRA_MAP = {
    "extra_link_summon": "link",
    "extra_xyz_summon": "xyz",
    "extra_synchro_summon": "synchro",
    "extra_fusion_summon": "fusion",
    "extra_ritual_summon": "ritual",
}
_FIELD_LOCS = ("LOCATION_MZONE", "LOCATION_SZONE", "LOCATION_ONFIELD",
               "LOCATION_EMZONE")


def meta():
    global _META
    if _META is None:
        base = CC.meta()
        conn = sqlite3.connect(f"file:{DB.CARD_DB}?mode=ro", uri=True)
        try:
            rows = conn.execute(
                "select id,setcode,atk,def,level,race,attribute from datas")
            extra = {int(r[0]): r[1:] for r in rows}
        finally:
            conn.close()
        out = {}
        for cid, m in base.items():
            d = dict(m)
            sc, atk, df, lv, race, attr = extra.get(int(cid),
                                                    (0, 0, 0, 0, 0, 0))
            t = int(m.get("type") or 0)
            d.update({"setcode": int(sc or 0), "atk": int(atk or 0),
                      "def": int(df or 0), "level": int(lv or 0),
                      "race": int(race or 0), "attribute": int(attr or 0),
                      "quickplay": bool(t & 0x10000),
                      "continuous": bool(t & 0x20000),
                      "field_spell": bool(t & 0x80000)})
            out[int(cid)] = d
        _META = out
    return _META


def card_meta(cid):
    return meta().get(int(cid)) or {"id": int(cid), "name": str(cid),
                                    "type": 0, "level": 0}


def cap_ranges(c):
    return c.extra.get("ranges") or []


def zone_ok(c, zone):
    rs = cap_ranges(c)
    if rs:
        locs = []
        for r in rs:
            if isinstance(r, str):
                locs.append(r)
            else:
                locs.append(str(r))
        if zone == "hand":
            return any("LOCATION_HAND" in r for r in locs)
        if zone == "grave":
            return any("LOCATION_GRAVE" in r for r in locs)
        if zone in ("field", "backrow"):
            return any(any(f in r for f in _FIELD_LOCS) for r in locs)
        return False
    if zone in ("field", "backrow"):
        return True
    if zone == "grave":
        return any(x in (c.response_events or ())
                   for x in ("TO_GRAVE", "REMOVE", "BANISHED"))
    return False


@lru_cache(maxsize=4096)
def roles(cid):
    cid = int(cid)
    caps = CC.caps_for(cid)
    m = card_meta(cid)
    self_eids = {c.effect_id for c in caps
                 if c.kind == "resource"
                 and "hand_self_summon" in (c.subtypes or ())}
    access = []
    for c in caps:
        if c.kind == "resource":
            for s in c.subtypes or ():
                if s == "hand_self_summon":
                    access.append({"kind": s, "cap": c, "zone": "hand",
                                   "to": "field"})
                elif s in EXTRA_MAP:
                    access.append({"kind": s, "cap": c, "zone": "any",
                                   "to": "field",
                                   "extra_type": EXTRA_MAP[s]})
                elif s == "send_deck_or_extra_to_grave":
                    access.append({"kind": s, "cap": c, "zone": "field",
                                   "to": "grave"})
        elif c.kind == "recovery" and c.effect_id not in self_eids:
            for s in c.subtypes or ():
                if s in ZONE_MAP:
                    z, to = ZONE_MAP[s]
                    access.append({"kind": s, "cap": c, "zone": z,
                                   "to": to})
    term = [c for c in caps if M.is_impedance(c) and c.counted]
    other = [c for c in caps if c.kind in (
        "discard", "lock", "protection", "direct_win", "recovery",
        "resource", "burn", "erase", "grave_banish")]
    extra_kind = any(m.get(k) for k in ("fusion", "synchro", "xyz", "link"))
    hand_play = False
    if m.get("monster") and not extra_kind and 1 <= m.get("level", 0) <= 4:
        hand_play = True
    if any(a["kind"] == "hand_self_summon" for a in access):
        hand_play = True
    if m.get("spell") or m.get("trap"):
        hand_play = True
    return {"cid": cid, "meta": m, "caps": tuple(caps), "access": tuple(access),
            "terminal": tuple(term), "other": tuple(other),
            "hand_play": hand_play, "extra_kind": extra_kind}


def terminal_units(cid):
    seen, n = set(), 0
    for c in roles(cid)["terminal"]:
        k = c.activation_group or (c.effect_id, c.kind)
        if k in seen:
            continue
        seen.add(k)
        n += 1
    return n


def access_kinds(cid):
    return [a["kind"] for a in roles(cid)["access"]]
