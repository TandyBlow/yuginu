"""Master card provenance union for mixed pools (split from mixed_pools)."""
import glob
import hashlib
import os
import sqlite3

from experiments.circular_v2.r251 import cards as C

from . import paths as P
from .mixed_const import GENERIC_ST, HANDTRAPS


def _h(*parts):
    return hashlib.sha256(":".join(str(p) for p in parts).encode()).hexdigest()


def _deck_paths():
    root = P.R23_DECKS
    return {os.path.splitext(os.path.basename(p))[0]: p
            for p in sorted(glob.glob(str(root / "*.ydk")))}


def _db_candidates(limit_per=600):
    con = sqlite3.connect(f"file:{P.CARD_DB}?mode=ro", uri=True)
    try:
        rows = con.execute(
            "select d.id, d.type from datas d join texts t on t.id=d.id "
            "where d.id between 1000 and 20000000 and length(t.desc)>=12 "
            "order by d.id").fetchall()
    finally:
        con.close()
    cats = {"normal": [], "effect": [], "spell": [], "trap": [],
            "fusion": [], "synchro": [], "xyz": [], "link": []}
    for cid, tp in rows:
        tp = int(tp or 0)
        if tp & C.EXTRA_MASK:
            if tp & C.TYPE_LINK:
                k = "link"
            elif tp & C.TYPE_XYZ:
                k = "xyz"
            elif tp & C.TYPE_SYNCHRO:
                k = "synchro"
            else:
                k = "fusion"
        elif tp & C.TYPE_SPELL:
            k = "spell"
        elif tp & C.TYPE_TRAP:
            k = "trap"
        elif tp & C.TYPE_MONSTER:
            k = "normal" if not (tp & C.TYPE_EFFECT) else "effect"
        else:
            continue
        cats[k].append(int(cid))
    out = {}
    for k, ids in cats.items():
        ids.sort(key=lambda c: _h("db", k, c))
        out[k] = ids[:int(limit_per)]
    return out


def master():
    """Union of real decks, prior pools, curated staples, DB distractors."""
    prov, main_decks, extra_decks = {}, {}, {}
    decks = _deck_paths()
    for name, path in decks.items():
        yd = P.read_ydk(path)
        for cid in yd["main"]:
            prov.setdefault(int(cid), "deck:%s:main" % name)
            main_decks.setdefault(int(cid), set()).add(name)
        for cid in yd["extra"]:
            prov.setdefault(int(cid), "deck:%s:extra" % name)
            extra_decks.setdefault(int(cid), set()).add(name)
    for p in sorted(glob.glob(str(P.R25_DECKS / "*.ydk"))):
        yd = P.read_ydk(p)
        for cid in yd["main"]:
            prov.setdefault(int(cid), "r25_deck:main")
        for cid in yd["extra"]:
            prov.setdefault(int(cid), "r25_deck:extra")
    r254 = P.read_json(P.R25_DECKS.parent.parent / "r254_results" /
                       "cross_archetype_pools.json")
    for k, v in r254["pools"].items():
        for cid in v["cids"]:
            prov.setdefault(int(cid), "r254_pool:%s" % k)
    for p in sorted(glob.glob(str(P.R256_OUT / "pools" / "*.json"))):
        d = P.read_json(p)
        for cid in list(d.get("main_cids") or []) + list(d.get("extra_cids") or []):
            prov.setdefault(int(cid), "r256_pool")
    r258 = P.read_json(P.R258_OUT / "pools" / "r258_pool.json")
    for cid in list(r258.get("main_cids") or []) + list(r258.get("extra_cids") or []):
        prov.setdefault(int(cid), "r258_pool")
    for cid in HANDTRAPS:
        prov.setdefault(int(cid), "curated:handtrap")
    for cid in GENERIC_ST:
        prov.setdefault(int(cid), "curated:generic_st")
    db = _db_candidates()
    order = ["effect", "normal", "spell", "trap", "fusion", "synchro",
             "xyz", "link"]
    i = 0
    while len(prov) < 1800 and any(i < len(db[k]) for k in order):
        for k in order:
            if i < len(db[k]):
                cid = db[k][i]
                prov.setdefault(cid, "db_distractor:%s" % k)
            if len(prov) >= 1800:
                break
        i += 1
    return {"prov": prov, "main_decks": main_decks,
            "extra_decks": extra_decks, "db": db}
