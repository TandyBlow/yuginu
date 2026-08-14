#!/usr/bin/env python3
"""临时: 检查卡组构成 + 随机垃圾卡组对比"""
import sys, os, io, random, sqlite3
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

def names(deck):
    return [c.name for c in deck]

def score(deck):
    r = score_deck(deck)
    return r['deck_total']

# 1. 卡组构成
for name, path in [('他妈西', 'decks/他妈西.ydk'), ('digital_bug_best', 'digital_bug_best.ydk')]:
    d = load_ydk(path)
    ns = names(d)
    print(f"{name} ({len(d)}卡):")
    print("  " + " ".join(ns))
    print(f"  deck_total={score(d)}")
    print()

# 2. 随机垃圾卡组对比（无体系，随机 SR/R/N）
conn = sqlite3.connect('scorer/cards.cdb')
pool_ids = [r[0] for r in conn.execute(
    "SELECT card_id FROM md_rarity WHERE rarity IN ('SR','R','N')")]
# 排除已在 best 里的卡，尽量选弱/无协同的：用 R/N
rn_ids = [r[0] for r in conn.execute(
    "SELECT card_id FROM md_rarity WHERE rarity IN ('R','N')")]
conn.close()

random.seed(42)
# 避免重复卡：从池里无放回抽 40 张
sample_ids = random.sample(rn_ids, 40)
garbage = []
for cid in sample_ids:
    card = db.get_card(cid)
    if card:
        card.effects = segment_effects(card)
        garbage.append(card)
print(f"随机垃圾卡组 (40张 R/N, 无体系): deck_total={score(garbage)}")
print("  构成: " + " ".join(names(garbage)[:15]) + " ...")

# 3. 多个随机种子取平均
scores = []
for seed in range(3):
    random.seed(seed)
    sample_ids = random.sample(rn_ids, 40)
    g = []
    for cid in sample_ids:
        card = db.get_card(cid)
        if card:
            card.effects = segment_effects(card)
            g.append(card)
    scores.append(score(g))
print(f"随机垃圾×3种子的平均: {sum(scores)/len(scores):.1f} ({[round(s,1) for s in scores]})")
