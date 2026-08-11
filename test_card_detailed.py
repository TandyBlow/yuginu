"""Detailed test of card 365213 atoms and properties."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'scorer'))

from database.card_db import CardDatabase
from parser.text_parser import segment_effects

BASE = os.path.dirname(__file__)
db = CardDatabase(
    os.path.join(BASE, 'cards.cdb'),
    os.path.join(BASE, 'strings.conf')
)
card = db.get_card(365213)
effects = segment_effects(card)[1]  # 行1=主要效果（2026-08-11 ceffects 二维化）

for e in effects:
    print(f"Effect {e.id}:")
    print(f"  text: {e.effect_text[:80]}")
    print(f"  atoms ({len(e.atoms)}):")
    for a in e.atoms:
        print(f"    type={a.type}, base_value={a.base_value}")
        if hasattr(a, 'source_locations') and a.source_locations:
            print(f"    source_locations={a.source_locations}")
        if hasattr(a, 'scopes_groups') and a.scopes_groups:
            print(f"    scopes_groups={a.scopes_groups}")
        if hasattr(a, 'quantity') and a.quantity is not None:
            print(f"    quantity={a.quantity}")
    print()
