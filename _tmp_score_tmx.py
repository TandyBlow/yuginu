#!/usr/bin/env python3
"""给他妈西打分——现解析（新 parser，不走 pickle）"""
import sys, os, io
BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(BASE, 'scorer'))
if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

from database.card_db import CardDatabase
from parser.text_parser import segment_effects
from scoring.aggregator import score_deck

db = CardDatabase(os.path.join(BASE, 'scorer', 'cards.cdb'),
                  os.path.join(BASE, 'strings.conf'))

ids = []
with open(os.path.join(BASE, 'decks', '他妈西.ydk'), encoding='utf-8-sig') as f:
    for line in f:
        line = line.strip()
        if line and not line.startswith(('#', '!')):
            try:
                ids.append(int(line))
            except ValueError:
                pass

deck = []
missing = []
for cid in ids:
    card = db.get_card(cid)
    if card is None:
        missing.append(cid)
        continue
    card.effects = segment_effects(card)
    deck.append(card)
if missing:
    print(f"[警告] {len(missing)} 张不在DB: {missing[:5]}")

r = score_deck(deck)
print(f"他妈西: {len(deck)} 卡")
print(f"deck_total={r['deck_total']}  D1_ICP={r['avg_D1']}  D2_ACC={r['avg_D2']}  D3_SYN={r['avg_D3']}  D4_MAT={r['avg_D4']}  D5_EFF={r['avg_D5']}")
print()
for cr in sorted(r['cards'], key=lambda x: -x['total']):
    print(f"  {cr['card_name']:<20s} total={cr['total']:5.1f}  ICP={cr['D1_ICP']:5.1f}  ACC={cr['D2_ACC']:5.1f}  SYN={cr['D3_SYN']:5.1f}  EFF={cr['D5_EFF']:5.1f}")
