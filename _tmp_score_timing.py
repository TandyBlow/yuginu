#!/usr/bin/env python3
"""诊断: 他妈西打分两条路径耗时分解 + 结果"""
import sys, os, io, time, pickle
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'scorer'))
if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

BASE = os.path.dirname(os.path.abspath(__file__))

# ---- 路径A: 现解析 (bench_p0 方式) ----
from database.card_db import CardDatabase
from parser.text_parser import segment_effects

t0 = time.time()
db = CardDatabase(os.path.join(BASE, 'scorer', 'cards.cdb'),
                  os.path.join(BASE, 'strings.conf'))
t1 = time.time()
print(f"[A] 加载 CardDatabase: {t1-t0:.1f}s")

def load_ydk(path):
    ids = []
    with open(path, 'r', encoding='utf-8-sig') as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#') or line.startswith('!'):
                continue
            try:
                ids.append(int(line))
            except ValueError:
                continue
    deck = []
    for cid in ids:
        card = db.get_card(cid)
        if card is None:
            continue
        card.effects = segment_effects(card)
        deck.append(card)
    return deck, ids

t2 = time.time()
deck, ids = load_ydk(os.path.join(BASE, 'decks', '他妈西.ydk'))
t3 = time.time()
print(f"[A] get_card + segment_effects {len(ids)}张: {t3-t2:.1f}s")

from scoring.aggregator import score_deck
t4 = time.time()
r = score_deck(deck)
t5 = time.time()
print(f"[A] score_deck: {t5-t4:.1f}s")
print(f"[A] deck_total={r['deck_total']}  D1={r['avg_D1']}  D2={r['avg_D2']}  D3={r['avg_D3']}  D4={r['avg_D4']}  D5={r['avg_D5']}")
print(f"[A] 总耗时(含db加载): {t5-t0:.1f}s")
print()

# ---- 路径B: pickle 加载 (GA 方式) ----
t0 = time.time()
with open(os.path.join(BASE, 'precomputed_cards_cards.pkl'), 'rb') as f:
    all_cards = pickle.load(f)
t1 = time.time()
print(f"[B] 加载 precomputed_cards_cards.pkl ({len(all_cards)}张): {t1-t0:.1f}s")
deckB = [all_cards[cid] for cid in ids if cid in all_cards]
print(f"[B] 取到 {len(deckB)} 张 (已有解析effects, 不重跑 segment_effects)")
t2 = time.time()
rB = score_deck(deckB)
t3 = time.time()
print(f"[B] score_deck: {t3-t2:.1f}s")
print(f"[B] deck_total={rB['deck_total']}  D1={rB['avg_D1']}  D2={rB['avg_D2']}  D3={rB['avg_D3']}  D4={rB['avg_D4']}  D5={rB['avg_D5']}")
print(f"[B] 总耗时(含pickle加载): {t3-t0:.1f}s")
