#!/usr/bin/env python3
import sys, os, io
BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(BASE, 'scorer'))
if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
from database.card_db import CardDatabase
from parser.text_parser import segment_effects
from scoring.icp._effect_icp_core import calculate_effect_icp
from scoring.icp._body_stats import _calculate_battle_stat_icp
from scoring.icp._self_lock import _apply_self_lock_penalty
from scoring.icp._meta_synergy import _meta_effect_grant_bonus
from scoring.icp._restriction import _use_restriction_penalty, _resource_conversion_bonus, _cross_effect_constraint_penalty
from scoring.icp._shared_resource import _shared_resource_penalty
from scoring.icp._self_destruct import _post_success_self_destruct_cost, _self_destruct_design_cost
from scoring.icp._shared_opt import _shared_opt_adjustment
from scoring.icp._synergy_bonuses import _self_enabling_chain_bonus, _cost_reuse_bonus

db = CardDatabase(os.path.join(BASE, 'scorer', 'cards.cdb'), os.path.join(BASE, 'strings.conf'))
for cid in (90303227, 54919528, 90448279):
    card = db.get_card(cid)
    card.effects = segment_effects(card)
    raw = 0.0
    for e in card.effects:
        raw += calculate_effect_icp(e, card, None)
    print(f"--- {card.name} (ID={cid}) ATK={card.atk} DEF={card.def_value} ---")
    print(f"  effects 小计: {raw:.2f}")
    bs = _calculate_battle_stat_icp(card)
    print(f"  身板 battle_stat_icp: {bs:.2f}")
    raw2 = raw + bs
    raw2 -= _shared_resource_penalty(card)
    raw2 -= _self_destruct_design_cost(card)
    raw2 -= _post_success_self_destruct_cost(card)
    raw2 += _resource_conversion_bonus(card)
    raw2 += _self_enabling_chain_bonus(card)
    raw2 += _cost_reuse_bonus(card)
    raw2 += _meta_effect_grant_bonus(card)
    raw2 += _apply_self_lock_penalty(card)
    raw2 += _use_restriction_penalty(card, None)
    raw2 += _shared_opt_adjustment(card, None)
    raw2 -= _cross_effect_constraint_penalty(card)
    print(f"  raw 完整累计: {raw2:.2f}  ×0.6={raw2*0.6:.2f}  → clamp={min(max(raw2*0.6,0),10):.1f}")
