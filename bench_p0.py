#!/usr/bin/env python3
"""P0 基准验证 — 当前代码现解析（绕过旧 pickle），他妈西 vs digital_bug"""
import sys, os, io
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

DECKS = [
    ('他妈西', 'decks/他妈西.ydk'),
    ('digital_bug_best', 'digital_bug_best.ydk'),
    ('digital_bug_improved', 'decks/digital_bug_improved.ydk'),
    ('digital_bug_optimized', 'decks/digital_bug_optimized.ydk'),
    ('digital_bug_systematic', 'decks/digital_bug_systematic.ydk'),
]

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
    missing = []
    for cid in ids:
        card = db.get_card(cid)
        if card is None:
            missing.append(cid)
            continue
        try:
            card.effects = segment_effects(card)
        except Exception as e:
            print(f"    解析失败 id={cid} {getattr(card,'name','?')}: {e}")
            card.effects = []
        deck.append(card)
    if missing:
        print(f"    [警告] {len(missing)} 张卡不在DB: {missing[:5]}")
    return deck

for name, path in DECKS:
    print(f"=== {name} ({path}) ===")
    deck = load_ydk(path)
    result = score_deck(deck, enable_combo_search=False)
    cards = result['cards']
    n_eff0 = sum(1 for c in deck if not c.effects)
    print(f"  {result['card_count']} cards (无effect解析: {n_eff0})")
    print(f"  deck_total={result['deck_total']}  D1_ICP={result['avg_D1']}  D2_ACC={result['avg_D2']}  "
          f"D3_SYN={result['avg_D3']}  D4_MAT={result['avg_D4']}  D5_EFF={result['avg_D5']}")
    role = result['role_distribution']
    if role:
        print(f"  roles: {dict(sorted(role.items(), key=lambda x: -x[1]))}")
    top = cards[:3]
    bot = cards[-3:]
    for label, grp in (('TOP', top), ('BOT', bot)):
        for cr in grp:
            print(f"    {label} {cr['card_name']:<18s} total={cr['total']:5.1f} "
                  f"ICP={cr['D1_ICP']:5.1f} ACC={cr['D2_ACC']:5.1f} SYN={cr['D3_SYN']:5.1f} "
                  f"EFF={cr['D5_EFF']:5.1f} ({cr['monster_type']})")
    print()
