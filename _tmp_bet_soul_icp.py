#!/usr/bin/env python3
"""赌上你的灵魂 ICP=1.0 分解诊断"""
import sys, os, io
BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(BASE, 'scorer'))
if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

from database.card_db import CardDatabase
from parser.text_parser import segment_effects
from scoring.icp import calculate_icp, _use_restriction_penalty
from scoring.icp._effect_icp_core import calculate_effect_icp
from scoring.icp._core import _apply_self_lock_penalty
from scoring.icp._restriction import _extract_costs_for_icp
from scoring.icp._body_stats import _calculate_battle_stat_icp
from scoring.icp._shared_resource import _shared_resource_penalty
from scoring.icp._self_destruct import _post_success_self_destruct_cost, _self_destruct_design_cost
from scoring.icp._meta_synergy import _meta_effect_grant_bonus
from scoring.icp._shared_opt import _shared_opt_adjustment
from scoring.icp._synergy_bonuses import _self_enabling_chain_bonus, _cost_reuse_bonus
from scoring.icp._restriction import _resource_conversion_bonus, _cross_effect_constraint_penalty

db = CardDatabase(os.path.join(BASE, 'scorer', 'cards.cdb'),
                  os.path.join(BASE, 'strings.conf'))
card = db.get_card(54562327)
print("卡名:", card.name)
print("类型:", card.card_type_name, "| 魔法种类:", getattr(card, 'magic_type', None))
print("字段 archetypes:", card.archetypes)
print("named_references:", list(card.named_references))
print("field_references:", list(card.field_references))
card.effects = segment_effects(card)
print("\n=== 解析出的效果 ===")
for i, e in enumerate(card.effects):
    print(f"\n--- Effect {i}: trigger={e.trigger_condition.name if hasattr(e.trigger_condition,'name') else e.trigger_condition}")
    print(f"    条件: {e.condition_text[:120]}")
    print(f"    效果: {e.effect_text[:150] if e.effect_text else '(无)'}")
    print(f"    spell_speed={e.spell_speed} quick={e.is_quick_effect} choose_one_group={e.choose_one_group_id}")
    print(f"    costs({len(e.costs)}):")
    for c in e.costs:
        print(f"      cost type={getattr(c,'cost_type',None)} name={getattr(c,'name',None)} value={getattr(c,'value',None)}")
    print(f"    atoms({len(e.atoms)}):")
    for a in e.atoms:
        print(f"      atom type={a.type:<30s} base={a.base_value:>6.2f}  scope={getattr(a,'scope_conditions',None)}")

print("\n=== ICP 逐项分解 ===")
total = 0.0
print("\n[1] 各效果 calculate_effect_icp:")
for i, e in enumerate(card.effects):
    if e.trigger_condition.name in ('RITUAL_CONDITION','SUMMON_RULE','NAME_TREATED_AS_ARCHETYPE','NAME_TREATED_AS_SPECIFIC_CARD','USE_RESTRICTION'):
        print(f"    Effect {i}: 跳过 ({e.trigger_condition.name})")
        continue
    v = calculate_effect_icp(e, card, deck=None)
    total += v
    print(f"    Effect {i} ({e.trigger_condition.name}): {v:.2f}")

if card.card_type_name == 'MONSTER':
    v = _calculate_battle_stat_icp(card)
    print(f"\n[2] 身板 battle_stat_icp: {v:.2f}")
    total += v
else:
    print("\n[2] 非怪兽, 无身板分")

print(f"\n[3] _shared_resource_penalty: -{_shared_resource_penalty(card):.2f}")
total -= _shared_resource_penalty(card)
print(f"[4] _self_destruct_design_cost: -{_self_destruct_design_cost(card):.2f}")
total -= _self_destruct_design_cost(card)
print(f"[5] _post_success_self_destruct_cost: -{_post_success_self_destruct_cost(card):.2f}")
total -= _post_success_self_destruct_cost(card)
print(f"[6] _resource_conversion_bonus: +{_resource_conversion_bonus(card):.2f}")
total += _resource_conversion_bonus(card)
print(f"[7] _self_enabling_chain_bonus: +{_self_enabling_chain_bonus(card):.2f}")
total += _self_enabling_chain_bonus(card)
print(f"[8] _cost_reuse_bonus: +{_cost_reuse_bonus(card):.2f}")
total += _cost_reuse_bonus(card)
print(f"[9] _meta_effect_grant_bonus: +{_meta_effect_grant_bonus(card):.2f}")
total += _meta_effect_grant_bonus(card)
print(f"[10] _apply_self_lock_penalty: {_apply_self_lock_penalty(card):.2f}")
total += _apply_self_lock_penalty(card)
print(f"[11] _use_restriction_penalty(无deck): {_use_restriction_penalty(card, None):.2f}")
total += _use_restriction_penalty(card, None)
print(f"[12] _shared_opt_adjustment: {_shared_opt_adjustment(card, None):.2f}")
total += _shared_opt_adjustment(card, None)
print(f"[13] _cross_effect_constraint_penalty: -{_cross_effect_constraint_penalty(card):.2f}")
total -= _cross_effect_constraint_penalty(card)

from probability_tables import ICP_SCALE_FACTOR
print(f"\n=== raw total = {total:.2f} ===")
print(f"clamp(total * ICP_SCALE_FACTOR={ICP_SCALE_FACTOR}, 0, 10) = {min(max(total*ICP_SCALE_FACTOR,0),10):.2f}")
print(f"calculate_icp 返回值: {calculate_icp(card, deck=None)}")
