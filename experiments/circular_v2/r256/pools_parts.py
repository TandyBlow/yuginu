"""DB queries and deterministic candidate shortlists for R25.6 pools."""
import random
import sqlite3

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r254 import profile as PROFILE

from . import paths as P

EXTRA_MASK = 0x40 | 0x2000 | 0x800000 | 0x4000000
_ROWS = None


def rows():
    global _ROWS
    if _ROWS is not None:
        return _ROWS
    con = sqlite3.connect(f"file:{P.CARD_DB}?mode=ro", uri=True)
    try:
        _ROWS = con.execute(
            "select d.id,d.type,d.level,d.race,d.attribute,d.setcode,"
            "t.name,t.desc from datas d join texts t on t.id=d.id"
            " order by d.id").fetchall()
    finally:
        con.close()
    return _ROWS


def indexed_set():
    return set(int(x) for x in C.all_ids())


def is_extra_type(t):
    return bool(int(t) & EXTRA_MASK)


def main_indexed():
    idx = indexed_set()
    return [r for r in rows() if int(r[0]) in idx and not is_extra_type(r[1])]


def extra_indexed():
    idx = indexed_set()
    return [r for r in rows() if int(r[0]) in idx and is_extra_type(r[1])]


def setcode_lane(sc, code=0x132):
    for i in range(4):
        if ((int(sc or 0) >> (16 * i)) & 0xFFFF) == code:
            return True
    return False


def level_of(row):
    t, lv = int(row[1]), int(row[2] or 0)
    return (lv & 0xFF) if (t & 0x1000000) else lv


def deck_union_cids(include_md=True):
    paths = list(P.R23_DECKS.glob("*.ydk")) + list(P.R25_DECKS.glob("*.ydk"))
    if include_md and P.MD_DECK.exists():
        paths += list(P.MD_DECK.glob("*.ydk"))
    out = set()
    for p in sorted(paths):
        try:
            d = P.read_ydk(p)
        except Exception:
            continue
        out |= set(int(c) for c in d["main"] + d["extra"])
    return out


def mathmech_main():
    return [int(r[0]) for r in main_indexed()
            if setcode_lane(r[5], 0x132)]


def cyberse_lv14():
    out = []
    for r in main_indexed():
        if (int(r[1]) & 1) and (int(r[1]) & 0x20) and int(r[3]) == 16777216 \
                and 1 <= level_of(r) <= 4:
            out.append(int(r[0]))
    return out


def support_text_cids():
    out = []
    for r in main_indexed():
        desc = r[7] or ""
        if "电子界族" in desc and "卡组" in desc:
            out.append(int(r[0]))
        elif "「斩机」" in desc and "卡组" in desc:
            out.append(int(r[0]))
    return sorted(set(out))


def _sql_prefilter(sql):
    con = sqlite3.connect(f"file:{P.CARD_DB}?mode=ro", uri=True)
    try:
        return [int(r[0]) for r in con.execute(sql)]
    finally:
        con.close()


def index_quick_hand(cid):
    try:
        effs = C.effects(int(cid)) or ()
    except Exception:
        return False
    for e in effs:
        if not str(e.get("kind") or "").startswith("quick"):
            continue
        rg = " ".join(str(x) for x in (e.get("ranges") or ()))
        if "LOCATION_HAND" in rg:
            return True
    return False


def handtrap_shortlist():
    ex = "(d.type & %d)=0" % EXTRA_MASK
    ids = _sql_prefilter(
        "select d.id from datas d join texts t on t.id=d.id "
        "where (d.type & 1)!=0 and " + ex + " and t.desc like '%手卡%' "
        "and t.desc like '%发动%' order by d.id")
    idx = indexed_set()
    return [c for c in ids if c in idx and index_quick_hand(c)]


def tech_shortlist():
    ex = "(d.type & %d)=0" % EXTRA_MASK
    return _sql_prefilter(
        "select d.id from datas d join texts t on t.id=d.id "
        "where (d.type & (0x2|0x4))!=0 and " + ex + " and t.desc like "
        "'%发动%' and (t.desc like '%无效%' or t.desc like '%破坏%') "
        "order by d.id")


def support_st_cids():
    ex = "(d.type & %d)=0" % EXTRA_MASK
    ids = _sql_prefilter(
        "select d.id from datas d join texts t on t.id=d.id "
        "where (d.type & (0x2|0x4))!=0 and " + ex + " and t.desc like "
        "'%电子界%' and t.desc like '%卡组%' order by d.id")
    idx = indexed_set()
    return [c for c in ids if c in idx]


def support_monster_cids():
    st = set(support_st_cids())
    return [c for c in support_text_cids() if c not in st]


def confirmed_handtraps(cands, limit, seed, attempts=60):
    cs = sorted(set(int(c) for c in cands if int(c) in indexed_set()))
    rng = random.Random(int(seed))
    rng.shuffle(cs)
    out = []
    for cid in cs[:int(attempts)]:
        try:
            flags = PROFILE.profile(cid).get("flags") or {}
        except Exception:
            continue
        if flags.get("hand_trap"):
            out.append(int(cid))
        if len(out) >= int(limit):
            break
    return out


def frozen_pool_main():
    p = P.V2 / "r254_results" / "cross_archetype_pools.json"
    if not p.exists():
        return []
    raw = P.read_json(p)["pools"]["50"]["cards"]
    idx = indexed_set()
    return sorted({int(c["cid"]) for c in raw
                   if int(c["cid"]) in idx and not C.is_extra(int(c["cid"]))})


def distractor_pool(seed):
    idx = indexed_set()
    out = []
    for r in main_indexed():
        if setcode_lane(r[5], 0x132) or int(r[3]) == 16777216:
            continue
        out.append(int(r[0]))
    rng = random.Random(int(seed))
    rng.shuffle(out)
    return out
