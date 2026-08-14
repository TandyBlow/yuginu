#!/usr/bin/env python3
"""一次性：现解析 随机垃圾卡组 vs digital_bug_improved 同场对比（复现卡组评分异常）"""
import sys, os, io, random
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'scorer'))
if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

from database.card_db import CardDatabase
from parser.text_parser import segment_effects
from scoring.aggregator import score_deck

db = CardDatabase(
    os.path.join(os.path.dirname(__file__), 'scorer', 'cards.cdb'),
    os.path.join(os.path.dirname(__file__), 'strings.conf'),
)

# 全卡池 id（主卡/额外分类）
all_ids = [c.id for c in db.get_all_cards()]
main_ids = []
extra_ids = []
for cid in all_ids:
    card = db.get_card(cid)
    if card is None:
        continue
    mt = card.monster_type.name if card.monster_type else None
    if mt in ('FUSION', 'SYNCHRO', 'XYZ', 'LINK'):
        extra_ids.append(cid)
    else:
        main_ids.append(cid)
print(f"主卡候选 {len(main_ids)}, 额外候选 {len(extra_ids)}")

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
        try:
            card.effects = segment_effects(card)
        except Exception:
            card.effects = []
        deck.append(card)
    return deck

def make_random():
    random.seed()
    main = random.sample(main_ids, min(40, len(main_ids)))
    extra = random.sample(extra_ids, min(15, len(extra_ids)))
    deck = []
    for cid in main + extra:
        card = db.get_card(cid)
        if card is None:
            continue
        try:
            card.effects = segment_effects(card)
        except Exception:
            card.effects = []
        deck.append(card)
    return deck

def score_deck_quick(name, deck):
    result = score_deck(deck)
    print(f"{name}: deck_total={result['deck_total']}  D1_ICP={result['avg_D1']}  D2_ACC={result['avg_D2']}  "
          f"D3_SYN={result['avg_D3']}  D5_EFF={result['avg_D5']}  {result['card_count']}cards")

score_deck_quick("improved(基准)", load_ydk('decks/digital_bug_improved.ydk'))

for i in range(3):
    deck = make_random()
    score_deck_quick(f"随机垃圾#{i+1}", deck)
