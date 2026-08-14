"""Detailed test for card 365213 parsing."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'scorer'))

from database.card_db import CardDatabase
from parser.text_parser import (
    segment_effects, _segment_effect_text, _strip_preamble, 
    _filter_psct_notes, _extract_cardname_frequency, _segment_text,
    _parse_single_effect
)
from parser.atom_extractor import extract_atoms
from model.card import ActivationSource

BASE = os.path.dirname(__file__)

db = CardDatabase(
    os.path.join(BASE, 'cards.cdb'),
    os.path.join(BASE, 'strings.conf')
)
card = db.get_card(365213)
print(f"Card: {card.name} (ID={card.id})")
print(f"Type: {card.card_type_name}")
print("=" * 60)

# Trace the full pipeline step by step
text = card.effect_text.strip()
print(f"Raw text ({len(text)} chars):")
print(repr(text[:300]))
print()

# Step 1: _filter_psct_notes
text2 = _filter_psct_notes(text)
print("After _filter_psct_notes:")
print(repr(text2[:300]))
print()

# Step 2: _strip_preamble
text3 = _strip_preamble(text2, card)
print("After _strip_preamble:")
print(repr(text3[:300]))
print()

# Step 3: _segment_text
segments = []
import re
segments_raw = re.split(r'(?=[\u2460-\u2473])', text3)
segments = [s.strip() for s in segments_raw if s.strip()]
print(f"Segments: {len(segments)}")
for i, s in enumerate(segments):
    print(f"  Segment {i}: {repr(s[:120])}")
print()

# Step 4: extract atoms from each segment
for i, s in enumerate(segments):
    atoms = extract_atoms(s, card)
    print(f"Segment {i} atoms: {[a.type for a in atoms]}")
    # Also check what extract_atoms sees for the B2 regex
    import re
    b2_match = re.search(r'选.{0,60}在卡组最上面放置', s)
    print(f"  B2 match: {b2_match}")
    if b2_match:
        print(f"  B2 group: {b2_match.group()}")
