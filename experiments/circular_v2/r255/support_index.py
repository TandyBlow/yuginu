"""Metadata-level support lookup and frozen generic mechanism pool."""
import json
import sqlite3
from functools import lru_cache

from experiments.circular_v2.r251 import cards as C, filters as FL
from . import paths as P

_KNOWN = None


def _known_counts():
    global _KNOWN
    if _KNOWN is not None:
        return _KNOWN
    counts = {}
    dirs = [P.R23_DECKS, P.R25_DECKS]
    if P.R254_OUT.exists():
        try:
            raw = P.read_json(P.R254_OUT / "cross_archetype_pools.json")
            for pool in (raw.get("pools") or {}).values():
                for c in pool.get("cards") or ():
                    counts[int(c["cid"])] = counts.get(int(c["cid"]), 0) + 1
        except Exception:
            pass
    for d in dirs:
        if not d.exists():
            continue
        for p in d.glob("*.ydk"):
            try:
                dk = P.read_ydk(p)
            except Exception:
                continue
            for c in dk["main"] + dk["extra"]:
                counts[int(c)] = counts.get(int(c), 0) + 1
    _KNOWN = sorted(counts, key=lambda c: (-counts[c], c))
    return _KNOWN


def _meta(cid):
    m = C.meta(int(cid))
    return {"code": int(cid), "type": int(m.get("type") or 0),
            "race": int(m.get("race") or 0),
            "attribute": int(m.get("attribute") or 0),
            "level": m.get("level"), "attack": int(m.get("atk") or 0),
            "defense": int(m.get("def") or 0),
            "setcode": int(m.get("setcode") or 0),
            "name": m.get("name") or ""}


def _zone_ok(cid, zone):
    extra = C.is_extra(int(cid))
    z = str(zone or "DECK").upper()
    if z in ("EXTRA", "EDECK"):
        return extra
    return not extra


@lru_cache(maxsize=4096)
def _scan(key, exclude_t, limit, zone):
    flt = json.loads(key)
    known = _known_counts()
    seen = set(exclude_t)
    order = list(known) + [int(x) for x in C.all_ids()]
    out = []
    for cid in order:
        if cid in seen:
            continue
        seen.add(cid)
        if not _zone_ok(cid, zone):
            continue
        try:
            if not FL.match(_meta(cid), flt):
                continue
        except Exception:
            continue
        out.append(int(cid))
        if len(out) >= limit:
            break
    return tuple(out)


def first_support(flt, exclude=(), limit=2, zone="DECK"):
    if not flt:
        return []
    key = json.dumps(flt, sort_keys=True, ensure_ascii=False, default=str)
    return list(_scan(key, tuple(sorted(set(int(x) for x in exclude))),
                      int(limit), str(zone).upper()))


def text_cards(sql, params=()):
    con = sqlite3.connect(f"file:{P.CARD_DB}?mode=ro", uri=True)
    try:
        return [int(r[0]) for r in con.execute(sql, params)]
    finally:
        con.close()


def build_mechanism_pool():
    """Frozen pool from generic text patterns (not relation answers)."""
    pats = [
        ("gy_trigger", "t.desc like ?", "%被送去墓地的场合%"),
        ("gy_effect_trigger", "t.desc like ?", "%被效果送去墓地%"),
        ("gy_deck_trigger", "t.desc like ?", "%从卡组送去墓地%"),
        ("gy_self_summon", "t.desc like ?", "%墓地存在的场合%特殊召唤%"),
        ("gy_cost_trigger", "t.desc like ?", "%被送去墓地的场合才能发动。从卡组%"),
        ("deck_to_gy", "t.desc like ?", "%从卡组把%送去墓地%"),
        ("gy_revive", "t.desc like ?", "%从自己墓地把%特殊召唤%"),
    ]
    pool, sources = [], {}
    seen = set()
    for label, cond, val in pats:
        rows = text_cards(
            "select d.id from datas d join texts t on t.id=d.id "
            "where (d.type & 0x4000000)=0 and " + cond + " order by d.id",
            (val,))
        for cid in rows:
            if cid in seen:
                continue
            if not (C.is_monster(cid) or C.is_spell(cid) or C.is_trap(cid)):
                continue
            seen.add(cid)
            pool.append(cid)
            sources[str(cid)] = label
            if len(pool) >= 260:
                break
        if len(pool) >= 260:
            break
    return {"schema": "r255_mechanism_pool_v1", "selection": pats,
            "cids": pool, "sources": sources,
            "sha256_cids": P.canonical_sha(pool),
            "note": "generic text-pattern mechanism pool; no card relations"}


def load_mechanism_pool(path=None):
    p = P.Path(path) if path else P.OUT / "mechanism_pool.json"
    if p.exists():
        return P.read_json(p)
    rec = build_mechanism_pool()
    P.write_json(p, rec)
    return rec
