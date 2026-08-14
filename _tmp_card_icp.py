#!/usr/bin/env python3
"""临时: 他妈西每张卡 ICP"""
import sys, os, io
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'scorer'))
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

from database.card_db import CardDatabase
from parser.text_parser import segment_effects
from scoring.aggregator import score_deck

db = CardDatabase('scorer/cards.cdb', 'strings.conf')

def load_ydk(path):
    ids = [int(l.strip()) for l in open(path, encoding='utf-8-sig')
           if l.strip() and not l.startswith(('#', '!'))]
    deck = []
    for cid in ids:
        card = db.get_card(cid)
        if card:
            card.effects = segment_effects(card)
            deck.append(card)
    return deck

deck = load_ydk('decks/他妈西.ydk')
result = score_deck(deck)

# 按卡名聚合
from collections import OrderedDict
agg = OrderedDict()
for cr in result['cards']:
    name = cr['card_name']
    if name not in agg:
        agg[name] = {'icp': cr['D1_ICP'], 'total': cr['total'], 'n': 0}
    agg[name]['n'] += 1

rows = sorted(agg.items(), key=lambda kv: -kv[1]['icp'])
print(f"他妈西 {len(deck)}卡 → {len(rows)}种卡名, deck_total={result['deck_total']}")
print(f"{'ICP':>6} {'×':>2}  {'total':>6}  卡名")
for name, d in rows:
    print(f"{d['icp']:6.1f} {d['n']:>2}  {d['total']:6.1f}  {name}")
