"""一次性验证：card_type 重构前后逐卡打分对比（输出固定格式，供 diff）"""
import sys

sys.path.insert(0, 'scorer')

from database.card_db import CardDatabase
from parser.text_parser import segment_effects
from scoring.aggregator.score_card import score_card

db = CardDatabase('scorer/cards.cdb', 'strings.conf')
ids = [r[0] for r in db.conn.execute("SELECT id FROM datas ORDER BY id LIMIT 200")]
cards = []
for cid in ids:
    c = db.get_card(cid)
    if c is None:
        continue
    c.effects = segment_effects(c)
    cards.append(c)
deck = cards[:40]
for c in cards:
    r = score_card(c, deck)
    def _f(v):
        return f"{v:.6f}" if v is not None else "None"
    print(f"{c.id}\t{_f(r['total'])}\t{_f(r['D1_ICP'])}\t{_f(r['D2_ACC'])}"
          f"\t{_f(r['D3_SYN'])}\t{_f(r['D4_MAT'])}\t{_f(r['D5_EFF'])}")
