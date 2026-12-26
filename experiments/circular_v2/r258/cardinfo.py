"""Card identity, raw Lua and V2 JSON access (read-only, cached)."""
from functools import lru_cache

from experiments.circular_v2.r22 import card_meta as CM
from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r25 import v2_db as DB, v2_scan

T_MONSTER, T_SPELL, T_TRAP = 0x1, 0x2, 0x4
T_NORMAL, T_EFFECT, T_FUSION, T_SYNCHRO = 0x10, 0x20, 0x40, 0x2000
T_XYZ, T_PENDULUM, T_LINK, T_TOKEN = 0x800000, 0x1000000, 0x4000000, 0x4000
T_QUICKPLAY, T_CONTINUOUS, T_EQUIP = 0x10000, 0x20000, 0x40000
EXTRA_MASK = T_FUSION | T_SYNCHRO | T_XYZ | T_LINK


def meta(cid):
    return CM.meta(int(cid)) or {"code": int(cid), "name": str(int(cid)),
                                 "desc": "", "type": 0, "level": None,
                                 "race": 0, "attribute": 0, "setcode": 0}


def name(cid):
    return meta(cid).get("name") or str(int(cid))


def type_bits(cid):
    return int(meta(cid).get("type") or 0)


def is_monster(cid):
    return bool(type_bits(cid) & T_MONSTER)


def is_spell(cid):
    return bool(type_bits(cid) & T_SPELL)


def is_trap(cid):
    return bool(type_bits(cid) & T_TRAP)


def is_token(cid):
    return bool(type_bits(cid) & T_TOKEN)


def is_extra(cid):
    return bool(type_bits(cid) & EXTRA_MASK)


def is_pendulum(cid):
    return bool(type_bits(cid) & T_PENDULUM)


def is_quickplay(cid):
    return bool(type_bits(cid) & T_QUICKPLAY)


def is_continuous(cid):
    return bool(type_bits(cid) & T_CONTINUOUS)


def setcodes(cid):
    return C.setcodes(int(cid))


def alias_base(cid):
    try:
        return int(C.alias_base_cid(int(cid)))
    except Exception:
        return int(cid)


@lru_cache(maxsize=8192)
def raw_lua(cid):
    cid = int(cid)
    rs = _raw_store()
    txt = rs.get(cid)
    if txt is None and alias_base(cid) != cid:
        txt = rs.get(alias_base(cid))
    return txt


@lru_cache(maxsize=1)
def _raw_store():
    return v2_scan.RawStore()


@lru_cache(maxsize=4096)
def v2_doc(cid):
    cid = int(cid)
    try:
        c = C.index_card(cid)
        if c:
            return c
    except Exception:
        pass
    return None


def filter_matches(cid, filt):
    from experiments.circular_v2.r252 import schema as S
    try:
        return bool(S.matches_filter(int(cid), filt or {}))
    except Exception:
        return False


def card_brief(cid):
    m = meta(cid)
    return {"cid": int(cid), "name": m.get("name"), "type": int(m.get("type") or 0),
            "level": m.get("level"), "race": m.get("race_name"),
            "attribute": m.get("attr_name"), "atk": m.get("atk"),
            "def": m.get("def"), "setcodes": setcodes(cid),
            "is_token": is_token(cid), "is_extra": is_extra(cid)}
