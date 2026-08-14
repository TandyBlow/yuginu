#!/usr/bin/env python3
"""通用单卡 ICP 分解：多效果多原子求和 -> clamp"""
import sys, os, io
BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(BASE, 'scorer'))
if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
from database.card_db import CardDatabase
from parser.text_parser import segment_effects
from scoring.icp._effect_icp_core import calculate_effect_icp
from scoring.icp import calculate_icp

db = CardDatabase(os.path.join(BASE, 'scorer', 'cards.cdb'), os.path.join(BASE, 'strings.conf'))
cid = int(sys.argv[1])
card = db.get_card(cid)
card.effects = segment_effects(card)
print(f"卡名: {card.name}  (ID={cid})")
print(f"类型: {card.card_type_name}  怪兽类型: {getattr(card.monster_type,'name',None)}")
print(f"效果数: {len(card.effects)}")
raw = 0.0
for i, e in enumerate(card.effects):
    tc = e.trigger_condition.name if hasattr(e.trigger_condition,'name') else e.trigger_condition
    v = calculate_effect_icp(e, card, None)
    raw += v
    print(f"\n  Effect {i}: trigger={tc}  贡献={v:.2f}")
    print(f"    效果: {(e.effect_text or e.condition_text or '')[:110]}")
    for a in e.atoms:
        print(f"      atom {a.type:<28s} base={a.base_value:>5.2f}  quantity={getattr(a,'quantity',1)}")
    for c in e.costs:
        print(f"      cost {getattr(c,'cost_type',None)} value={getattr(c,'value',None)}")
print(f"\n  effects raw 小计 = {raw:.2f}")
icp = calculate_icp(card, None)
print(f"  calculate_icp 返回 = {icp}")
