#!/usr/bin/env python3
"""临时: K9-EX强制解除 卡组上下文 ICP 扣分来源诊断"""
import sys, os, io
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'scorer'))
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

from database.card_db import CardDatabase
from parser.text_parser import segment_effects
from scoring.icp import calculate_icp, named_card_dependency_score, scope_driven_named_card_requirement
from scoring.icp import recompute_deckbuilding_availability_from_deck, recompute_gameplay_availability_for_named_costs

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

deck = load_ydk('decks/他妈西.ydk')
card = db.get_card_by_name('K9-EX强制解除')
card.effects = segment_effects(card)

print("=== 独立 ICP ===")
icp0 = calculate_icp(card, deck=[])
print(f"calculate_icp(card, []) = {icp0:.3f}")

print("\n=== 卡组上下文各调整 ===")
icp_d = calculate_icp(card, deck)
print(f"calculate_icp(card, deck) = {icp_d:.3f}  (独立→卡组 ICP 变化: {icp_d - icp0:+.3f})")

# named_card_dependency_score
profiles = named_card_dependency_score(card, deck)
print(f"\nnamed_card_dependency_score → {len(profiles)} profiles")
for p in (profiles or []):
    print(f"  {p}")

# scope_driven_named_card_requirement
req = scope_driven_named_card_requirement(card, deck)
print(f"scope_driven_named_card_requirement → {req}")

# costs availability recompute
print("\n=== costs 重算 ===")
for eff in card.effects:
    for c in eff.costs:
        print(f"  cost type={c.type} qty={c.quantity} avail={c.availability_factor} rarity={c.condition_rarity_penalty} deckbuild={c.deckbuilding_availability} gameplay={c.gameplay_availability}")

# atoms 明细
print("\n=== atoms 明细 ===")
for i, eff in enumerate(card.effects):
    tc = eff.trigger_condition.name if hasattr(eff.trigger_condition, 'name') else str(eff.trigger_condition)
    print(f"eff{i} tc={tc}:")
    for a in eff.atoms:
        print(f"  {a.type} base={a.base_value} scope={a.scopes_groups}")
