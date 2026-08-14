"""临时脚本：查强欲之壶(55144522) 的 trigger_condition 与 atoms"""
import os, sys
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "scorer"))

from database.card_db import CardDatabase
from parser.text_parser import segment_effects

db = CardDatabase(os.path.join(ROOT, "cards.cdb"), os.path.join(ROOT, "strings.conf"))

for cid, label in [(55144522, "强欲之壶"), (89631139, "强欲而谦虚之壶"), (32452818, "黑魔术的帷幕")]:
    card = db.get_card(cid)
    if card is None:
        print(f"{cid} {label}: NOT FOUND")
        continue
    card.ceffects = segment_effects(card)
    print(f"\n=== {cid} {label} ({card.cname}) ===")
    for ri, row in enumerate(card.ceffects):
        for eff in row:
            tc = eff.trigger_condition
            print(f"  row{ri} eff.id={eff.id} trigger={tc.name if tc else None} spell_speed={eff.spell_speed} mandatory={eff.is_mandatory}")
            for a in eff.atoms:
                print(f"      atom: type={a.type!r} base={a.base_value} is_mult={a.is_multiplier}")
            if eff.condition_text:
                print(f"      cond: {eff.condition_text[:80]}")
            if eff.effect_text:
                print(f"      text: {eff.effect_text[:80]}")
