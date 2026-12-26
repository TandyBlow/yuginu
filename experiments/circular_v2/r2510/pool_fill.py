"""Fillers and main-monster helpers for the card pool."""
import sqlite3

from experiments.circular_v2.r251 import cards as C

from . import paths as P


def is_main_monster(cid):
    m = C.meta(int(cid))
    return bool(int(m.get("type") or 0) & C.TYPE_MONSTER)


def neutral_filler_pool(exclude_attr=None, exclude_race=None, cids=None):
    """No-effect normal monsters for witness decks (never route components)."""
    from experiments.circular_v2.r255 import deckbuild as DB
    base = list(DB.neutral_fillers())
    con = sqlite3.connect(f"file:{P.CARD_DB}?mode=ro", uri=True)
    try:
        rows = con.execute(
            "select d.id from datas d join texts t on t.id=d.id "
            "where (d.type & 0x21)=0x1 and (d.type & 0x4000)=0 "
            "and d.level between 1 and 4 and length(t.desc)<=12 "
            "order by d.id limit 400").fetchall()
        base += [int(r[0]) for r in rows]
    finally:
        con.close()
    out, seen = [], set()
    for cid in base:
        if cid in seen:
            continue
        seen.add(cid)
        m = C.meta(cid)
        if exclude_attr and int(m.get("attribute") or 0) == int(exclude_attr):
            continue
        if exclude_race and int(m.get("race") or 0) == int(exclude_race):
            continue
        if C.is_extra(cid) or C.is_trap(cid) or C.is_spell(cid):
            continue
        if cids is not None and cid not in cids:
            continue
        out.append(cid)
    return out


def filter_filler(pool, flt, avoid=()):
    """Pick a low-complexity concrete card matching a generic filter slot."""
    avoid = set(int(x) for x in avoid or ())
    cands = [c for c in pool.cids if c not in avoid and pool.matches(c, flt)]
    if not cands:
        return None
    cands.sort(key=lambda c: (len(pool.feat(c)["actions"]), c))
    return cands[0]
