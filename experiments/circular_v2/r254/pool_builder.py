"""Frozen 50/100/200 card pools for cross-archetype discovery."""
import random
import sqlite3
from pathlib import Path

from experiments.circular_v2.r251 import cards as AC
from . import paths as P

SEED = 254
MD_DECK = Path("D:/software/MDPro3/Deck")


def _real_deck_cards():
    out = {}
    paths = list(P.R23_DECKS.glob("*.ydk")) + \
        list(P.R253_OUT.glob("budget_le_*.ydk")) + \
        list(MD_DECK.glob("*.ydk"))
    for p in sorted(paths):
        try:
            d = P.read_ydk(p)
        except Exception:
            continue
        for c in d["main"] + d["extra"]:
            out.setdefault(int(c), set()).add(p.name)
    return out


def _db_index_ids():
    con = sqlite3.connect(f"file:{P.CARD_DB}?mode=ro", uri=True)
    try:
        rows = con.execute(
            "select id,type,setcode from datas where (type & 0x21)=0x21"
        ).fetchall()
    finally:
        con.close()
    indexed = set(int(x) for x in AC.all_ids())
    return [(int(i), int(t), int(s or 0)) for i, t, s in rows
            if int(i) in indexed]


def build_master(seed=SEED, size=200):
    rng = random.Random(int(seed))
    real_map = _real_deck_cards()
    real_ids = sorted(real_map)
    rng.shuffle(real_ids)
    n_real = min(len(real_ids), 120)
    real = real_ids[:n_real]
    dbrows = _db_index_ids()
    set_rows = [(i, s) for i, t, s in dbrows if s and i not in set(real)]
    rng.shuffle(set_rows)
    n_res = min(len(set_rows), 50)
    res = [i for i, _s in set_rows[:n_res]]
    used = set(real) | set(res)
    dist_pool = [i for i, _t, _s in dbrows if i not in used]
    rng.shuffle(dist_pool)
    n_dist = max(0, size - len(real) - len(res))
    dist = dist_pool[:n_dist]
    items = []
    for c in real:
        items.append({"cid": int(c), "source": "real_deck_resources",
                      "decks": sorted(real_map[c])[:6]})
    for c in res:
        items.append({"cid": int(c), "source": "resource_type_query"})
    for c in dist:
        items.append({"cid": int(c), "source": "random_distractor"})
    rng.shuffle(items)
    return items[:size]


def pool_record(items, size):
    chosen = items[:size]
    rec = {
        "schema": "r254_pool_v1", "seed": SEED, "size": size,
        "cards": chosen, "cids": [x["cid"] for x in chosen],
        "source_counts": {},
        "selection": "seeded shuffle of real deck resources + setcode "
                     "effect-monster query + random indexed distractors; "
                     "not selected by known answers",
    }
    counts = {}
    for x in chosen:
        counts[x["source"]] = counts.get(x["source"], 0) + 1
    rec["source_counts"] = counts
    rec["sha256_cids"] = P.canonical_sha(rec["cids"])
    return rec


def build_all(seed=SEED, sizes=(50, 100, 200), size=200):
    master = build_master(seed=seed, size=size)
    out = {"seed": seed, "master_size": len(master),
           "master_sha256": P.canonical_sha(master),
           "pools": {}}
    for sz in sizes:
        out["pools"][str(sz)] = pool_record(master, sz)
    return out
