"""Theme name -> setcode lanes via DB name lookup (no card-ID hardcode)."""
import sqlite3
from collections import Counter

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r253 import tactic as T

from . import paths as P

NEEDLE = {"mathmech": "斩机", "zhanji": "斩机"}


def theme_codes(theme):
    if not theme:
        return set()
    needle = NEEDLE.get(str(theme).lower(), str(theme))
    con = sqlite3.connect(f"file:{P.CARD_DB}?mode=ro", uri=True)
    try:
        rows = con.execute(
            "select d.id from datas d join texts t on t.id=d.id "
            "where t.name like ?", ("%" + needle + "%",)).fetchall()
    finally:
        con.close()
    cnt = Counter()
    for (cid,) in rows:
        for sc in C.setcodes(int(cid)):
            if int(sc):
                cnt[int(sc)] += 1
    if not cnt:
        return set()
    top = max(cnt.values())
    return {sc for sc, n in cnt.items() if n == top and n >= 2}


def theme_main_cards(pool, codes):
    return {int(c) for c in pool.get("main_cids") or ()
            if codes and set(C.setcodes(int(c))) & set(codes)}


def theme_tactic_ids(tactics, pool, codes):
    codes = set(codes or ())
    if not codes:
        return set()
    mains = [int(c) for c in pool.get("main_cids") or ()]
    extras = [int(c) for c in pool.get("extra_cids") or ()]
    theme_mains = [c for c in mains if set(C.setcodes(c)) & codes]
    out = set()
    for t in tactics:
        hit = False
        for z in ("H", "D", "E"):
            for s in t.get(z) or ():
                if s.get("k") == "named":
                    c = int(s["cid"])
                    if set(C.setcodes(c)) & codes:
                        hit = True
                else:
                    for f in s.get("filters") or ():
                        sc = {int(x) for x in
                              ((f or {}).get("setcards") or ())}
                        if sc & codes:
                            hit = True
            if hit:
                break
        if hit:
            out.add(t["id"])
    return out
