#!/usr/bin/env python3
import sys, os, io
BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(BASE, 'scorer'))
if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
from database.card_db import CardDatabase
from parser.text_parser import segment_effects
from scoring.icp._quality import _calculate_quality, _calculate_source
from probability_tables import ATOM_BASE_VALUES

db = CardDatabase(os.path.join(BASE, 'scorer', 'cards.cdb'), os.path.join(BASE, 'strings.conf'))
card = db.get_card(54562327)
card.effects = segment_effects(card)
e = card.effects[0]
a = e.atoms[0]
print("atom.type:", a.type, " base_value:", a.base_value)
print("ATOM_BASE_VALUES[SS_FROM_DECK]:", ATOM_BASE_VALUES.get("SS_FROM_DECK"))
print("atom.timing_window_multiplier:", getattr(a, 'timing_window_multiplier', None))
print("atom.sequential_dependency_discount:", getattr(a, 'sequential_dependency_discount', None))
print("atom.quantity:", getattr(a, 'quantity', None))
print("atom.scopes_groups:", getattr(a, 'scopes_groups', None))
q = _calculate_quality(a, card, e)
s = _calculate_source(a)
print("quality:", q)
print("source:", s)
