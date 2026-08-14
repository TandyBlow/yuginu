"""Verification: run segment_card over the full card pool, count crashes."""
import os, sys, time
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "scorer"))

from database.card_db import CardDatabase
from parser.text_parser import segment_card

db = CardDatabase(os.path.join(ROOT, "cards.cdb"), os.path.join(ROOT, "strings.conf"))

conn = db.conn
ids = [r[0] for r in conn.execute("SELECT id FROM datas ORDER BY id")]
print(f"total cards: {len(ids)}")

crashes = []
t0 = time.time()
for i, cid in enumerate(ids):
    card = db.get_card(cid)
    if card is None:
        continue
    try:
        card.ceffects = segment_card(card)
    except Exception as e:
        crashes.append((cid, card.cname, repr(e)))
        if len(crashes) >= 20:
            break
dt = time.time() - t0
print(f"parsed {i+1} cards in {dt:.1f}s")
if crashes:
    print(f"CRASHES ({len(crashes)}):")
    for cid, cn, e in crashes:
        print(f"  {cid} {cn}: {e}")
    sys.exit(1)
print("FULL-POOL PARSE OK")
