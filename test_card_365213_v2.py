"""Test card 365213 with hex dump to check for encoding issues."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'scorer'))

from database.card_db import CardDatabase
from parser.text_parser import segment_effects
from parser.atom_extractor import extract_atoms
import re

BASE = os.path.dirname(__file__)
db = CardDatabase(
    os.path.join(BASE, 'cards.cdb'),
    os.path.join(BASE, 'strings.conf')
)
card = db.get_card(365213)

# Check raw bytes from database
import sqlite3
conn = sqlite3.connect(os.path.join(BASE, 'cards.cdb'))
row = conn.execute("SELECT id, name, desc FROM texts WHERE id=?", (365213,)).fetchone()
conn.close()

print(f"Name from DB: {row[0]} {repr(row[1])}")
print(f"Desc hex bytes: {row[2].encode('utf-8').hex()[:200]}")
print(f"Desc length: {len(row[2])}")
print()

# Print the description with proper escaping
desc = row[2]
print("Description chars:")
for i, ch in enumerate(desc[:50]):
    print(f"  [{i}] U+{ord(ch):04X} ({ch})")

print()
print("=" * 60)

# Now test with a crafted text that should match B2
test_text1 = "作为这张卡的发动时的效果处理，从手卡·卡组选1只龙族·1星怪兽在卡组最上面放置。"
print(f"Test B2 regex on: {test_text1}")
m = re.search(r'选.{0,60}在卡组最上面放置', test_text1)
print(f"Match: {m}")
if m:
    print(f"  Group: '{m.group()}'")
    print(f"  Span: {m.span()}")

# Also test with circle prefix
test_text2 = "①：作为这张卡的发动时的效果处理，从手卡·卡组选1只龙族·1星怪兽在卡组最上面放置。"
print(f"\nTest B2 regex on (with circle): {test_text2}")
m = re.search(r'选.{0,60}在卡组最上面放置', test_text2)
print(f"Match: {m}")
if m:
    print(f"  Group: '{m.group()}'")

# Now parse the full card
print("\n" + "=" * 60)
effects = segment_effects(card)[1]  # 行1=主要效果（2026-08-11 ceffects 二维化）
print(f"Effects: {len(effects)}")
for e in effects:
    print(f"  Effect {e.id}: tc={e.trigger_condition}")
    print(f"    atom types: {[a.type for a in e.atoms]}")
    print(f"    atom count: {len(e.atoms)}")
