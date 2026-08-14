#!/usr/bin/env python3
import sys, os, io
BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(BASE, 'scorer'))
if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
from probability_tables import QUALITY, AND_COMPACT_PENALTY, SOURCE_LOCATION
from database.card_db import CardDatabase
from parser.text_parser import segment_effects

db = CardDatabase(os.path.join(BASE, 'scorer', 'cards.cdb'), os.path.join(BASE, 'strings.conf'))
card = db.get_card(54562327)
card.effects = segment_effects(card)
a = card.effects[0].atoms[0]

print("=== QUALITY 表相关值 ===")
for k in ['ARCHETYPE_MONSTER', 'ARCHETYPE_CARD', 'CARD_TYPE', 'CARD_TYPE_MONSTER', 'ATTRIBUTE', 'SUMMON_TYPE', 'SUMMON_TYPE_特殊召唤的怪兽']:
    print(f"  {k}: {QUALITY.get(k)}")
print("AND_COMPACT_PENALTY:", AND_COMPACT_PENALTY)
print()
print("=== atom.source_locations ===")
print("source_locations:", getattr(a, 'source_locations', None))
print("source_locations_and:", getattr(a, 'source_locations_and', None))
print("source_probabilities:", getattr(a, 'source_probabilities', None))
print("source_multiplier_bonus:", getattr(a, 'source_multiplier_bonus', None))
print("SOURCE_LOCATION HAND:", SOURCE_LOCATION.get('HAND'))
print("SOURCE_LOCATION 全部:", {k:v for k,v in SOURCE_LOCATION.items() if 'HAND' in k or 'FIELD' in k})
