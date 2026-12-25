"""Generic card metadata, index profiles and raw-Lua access for R25.1."""
import json
import sqlite3
from functools import lru_cache

from experiments.circular_v2.r22 import card_meta as CM

from . import paths

TYPE_MONSTER = 0x1
TYPE_SPELL = 0x2
TYPE_TRAP = 0x4
TYPE_EFFECT = 0x20
TYPE_FUSION = 0x40
TYPE_SYNCHRO = 0x2000
TYPE_TUNER = 0x1000
TYPE_XYZ = 0x800000
TYPE_LINK = 0x4000000
EXTRA_MASK = TYPE_FUSION | TYPE_SYNCHRO | TYPE_XYZ | TYPE_LINK

_CONN = None


def index():
    global _CONN
    if _CONN is None:
        _CONN = sqlite3.connect(f"file:{paths.R12_INDEX}?mode=ro", uri=True)
    return _CONN


def meta(cid):
    return CM.meta(int(cid)) or {"code": int(cid), "name": str(cid),
                                 "desc": "", "type": 0, "level": None,
                                 "race": 0, "attribute": 0, "setcode": 0}


def name(cid):
    return meta(cid).get("name") or str(cid)


def alias_base_cid(cid):
    from experiments.circular_v2.r23 import identity as ID
    seen, cur = set(), int(cid)
    while cur not in seen:
        seen.add(cur)
        try:
            al = int(ID.identity(cur).get("alias") or 0)
        except Exception:
            al = 0
        if not al:
            break
        cur = al
    return cur


@lru_cache(maxsize=20000)
def index_card(cid):
    cid = int(cid)
    row = index().execute("select json,status from card where card_id=?",
                          (cid,)).fetchone()
    if not row:
        base = alias_base_cid(cid)
        if base != cid:
            row = index().execute("select json,status from card where card_id=?",
                                  (base,)).fetchone()
    if not row:
        return None
    try:
        return json.loads(row[0])
    except Exception:
        return None


def effects(cid):
    c = index_card(cid) or {}
    return c.get("effects") or []


def effect(cid, eid):
    for e in effects(cid):
        if e.get("effect_id") == eid:
            return e
    return None


def type_bits(cid):
    return int(meta(cid).get("type") or 0)


def is_monster(cid):
    return bool(type_bits(cid) & TYPE_MONSTER)


def is_spell(cid):
    return bool(type_bits(cid) & TYPE_SPELL)


def is_trap(cid):
    return bool(type_bits(cid) & TYPE_TRAP)


def is_extra(cid):
    return bool(type_bits(cid) & EXTRA_MASK)


def is_effect(cid):
    return bool(type_bits(cid) & TYPE_EFFECT)


def is_tuner(cid):
    return bool(type_bits(cid) & TYPE_TUNER)


def level(cid):
    t = type_bits(cid)
    lv = meta(cid).get("level")
    if lv is None:
        return 0
    lv = int(lv)
    if t & 0x1000000:
        lv &= 0xFF
    return lv


def setcodes(cid):
    sc = int(meta(cid).get("setcode") or 0)
    out, shift = [], 0
    while sc:
        out.append((sc >> shift) & 0xFFFF)
        shift += 16
        if shift > 48:
            break
    return [x for x in out if x]


def in_setcode(cid, code):
    return (int(code) & 0xFFFF) in setcodes(cid)


@lru_cache(maxsize=1)
def _raw_store():
    from experiments.circular_v2.r25 import v2_scan
    return v2_scan.RawStore()


def raw_lua(cid):
    try:
        txt = _raw_store().get(int(cid))
        if txt is None:
            base = alias_base_cid(cid)
            if base != int(cid):
                txt = _raw_store().get(base)
        return txt
    except Exception:
        return None


def all_ids():
    return [r[0] for r in index().execute(
        "select card_id from card order by card_id")]


def meta_public(cid):
    m = meta(cid)
    return {"card": int(cid), "name": m.get("name"), "type": m.get("type"),
            "race": m.get("race"), "attribute": m.get("attribute"),
            "level": m.get("level"), "atk": m.get("atk"),
            "def": m.get("def"), "setcode": m.get("setcode")}
