"""_efficiency — 由 scoring/eff.py 拆出"""

import re
from typing import Optional

from model.card import Card, CardType, MonsterType, TrapType, TriggerCondition
from utils import clamp, converge_factor_for_threshold
from probability_tables import STAT_EXPECT

from ._delay import _calculate_delay_discount
from ._cost_availability import calculate_conditional_cost_penalty
from ._summon_rule import calculate_summon_rule_cost
from ._retention import (_calculate_tribute_cost, _calculate_trap_retention_cost, _calculate_monster_hand_retention_cost)
from ._stat_costs import calculate_stat_opportunity_cost, calculate_extra_deck_slot_cost

def calculate_efficiency(card: Card, icp_raw: float, deck: list[Card] | None = None) -> float:
    """计算D₅ EFF (0~10)

    spec §7 lines 13080-13201:
      EFF = clamp((raw_benefit × delay_discount) / max(raw_cost, 0.1) × 2, 0, 10)

    raw_cost 包含：
      - 基础卡位机会成本（1）
      - 通召权占用（requires_normal_summon）
      - conditional_cost_penalty（P52-FIX-5）
      - summon_rule_cost（P50-FIX-4）
      - lock_penalty_normalized（§4.3）
      - is_one_time_use
      - trap_retention_cost
      - monster_hand_retention_cost
      - tribute_cost_for_normal_summon（P37）
      - stat_opportunity_cost（P40-2）
      - extra_deck_slot_cost（P22）
      - 现有 atomic cost（cost_effective × availability）
      - named_card_slot_cost（P56-FIX-4）

    icp_raw: 已计算的ICP raw值（未缩放），避免内部重复计算。
    """

    # ========== 1. 收益 ==========
    # icp_raw is passed from caller per spec signature calculate_efficiency(C, icp_raw)

    # P13: 延迟收益折现
    delay_discount = _calculate_delay_discount(card)
    raw_benefit = icp_raw * delay_discount

    # ========== 2. 显式cost（现有逐原子模型）==========
    total_cost = 0.0

    all_effects = list(card.effects) + list(card.pendulum_effects)
    for eff in all_effects:
        for cost in eff.costs:
            cost_weights = {
                "COST_TRIBUTE": 1.5, "COST_DISCARD": 1.0,
                "COST_SEND_TO_GY": 1.0, "COST_BANISH": 1.5,
                "COST_LP": 0.0005,
                "COST_DETACH_XYZ_MATERIAL": 0.8,
                "COST_DETACH_XYZ_MATERIAL_MULTI": 1.2,
                "COST_RETURN_TO_HAND": 1.2,
                "COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY": 2.0,
                "COST_BANISH_FROM_HAND": 1.8, "COST_TRIBUTE_SELF": 1.0,
                "COST_DESTROY_OWN": 1.2, "COST_REMOVE_COUNTERS": 0.3,
                "COST_BANISH_SELF": 2.0,
                "COST_BANISH_SELF_FROM_FIELD": 3.0,
                "COST_BANISH_SELF_FROM_GY": 1.5,
                "COST_TRIBUTE_THRESHOLD": 2.0,
                "COST_BANISH_FROM_DECK_NAMED": 3.5,
                "COST_SELF_LP_HALF": 4.0,
                "COST_SEND_SELF_TO_GY_FROM_HAND": 2.0,
            }
            raw_cost = cost_weights.get(cost.type, 0.5) * cost.quantity
            cost_effective = raw_cost * (1.0 + cost.condition_rarity_penalty) * (1.0 - min(cost.synergy_rebate, 0.40))
            if cost.cost_as_effect_flag:
                cost_effective *= card.eff_conditional_cost_discount
            cost_effective *= max(cost.deckbuilding_availability, 0.1) * max(cost.gameplay_availability, 0.05)
            if cost.threshold_converge is not None:
                tc = cost.threshold_converge
                cost_effective *= tc.N_expected
                cost_effective *= converge_factor_for_threshold(tc.threshold_value)
            if cost.type == "COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY":
                for sc in cost.scope_constraints:
                    if sc.scope_type == "BATTLE_POSITION" and sc.value == "FACEUP":
                        cost_effective *= 1.15
                    if sc.scope_type == "CARD_TYPE" and sc.value in ("CONTINUOUS_ST", "CONTINUOUS_SPELL", "CONTINUOUS_TRAP"):
                        cost_effective *= 1.12
            if cost.type == "COST_BANISH_FROM_DECK_NAMED":
                if cost.scope and cost.scope.scope_type == "EXACT_NAME":
                    cost_effective *= 1.25
            total_cost += cost_effective

    # ========== 3. 隐性cost：通召权消耗 ==========
    if not card.requires_normal_summon:
        implicit_cost = 0.0
    elif card.card_type == CardType.MONSTER and card.level and card.level <= 4:
        implicit_cost = 0.5
    elif card.card_type == CardType.MONSTER and card.level and card.level >= 5:
        implicit_cost = 2.0
    else:
        implicit_cost = 0.0

    # P47-SYSFIX-GAP18: 额外卡组出场成本
    if card.card_type == CardType.MONSTER and card.monster_type in (
        MonsterType.FUSION, MonsterType.SYNCHRO, MonsterType.XYZ, MonsterType.LINK
    ):
        extra_deck_cost = 2.5
        extra_deck_cost += calculate_extra_deck_slot_cost(card)
        implicit_cost += extra_deck_cost

    total_cost += implicit_cost

    # ========== 4. raw_cost_flat：spec §7 平加项 ==========

    # 基础卡位机会成本
    raw_cost_flat = 1.0

    # 通召权占用（与上述implicit_cost中的通召权概念互补；此处保证1.0基线）
    # 若implicit_cost已含通召权，此处不再重复——但spec明确加1.0，故保留
    raw_cost_flat += (1.0 if card.requires_normal_summon else 0)

    # P52-FIX-5: conditional_cost_penalty（仅当deck不为None时，避免影响无deck调用）
    if deck is not None:
        raw_cost_flat += calculate_conditional_cost_penalty(card, deck)

    # P50-FIX-4: summon_rule_cost
    has_summon_rule = any(
        eff.trigger_condition == TriggerCondition.SUMMON_RULE for eff in card.effects
    )
    if has_summon_rule:
        raw_cost_flat += calculate_summon_rule_cost(card, deck)

    # §4.3: lock_penalty_normalized（自肃惩罚）
    if deck is not None and card.effects:
        from scoring.acc import _calculate_lock_opportunity_cost
        raw_cost_flat += clamp(_calculate_lock_opportunity_cost(card, deck), 0.0, 3.0)

    # is_one_time_use——检查card是否有效果被标记为一次性使用
    if any(eff.is_one_time_use for eff in card.effects):
        raw_cost_flat += 0.5

    # trap_retention_cost
    raw_cost_flat += _calculate_trap_retention_cost(card)

    # monster_hand_retention_cost
    raw_cost_flat += _calculate_monster_hand_retention_cost(card)

    # P37: tribute_cost_for_normal_summon
    raw_cost_flat += _calculate_tribute_cost(card)

    # P40-2: stat_opportunity_cost
    if (card.monster_type == MonsterType.NORMAL
        and card.requires_normal_summon
        and card.level is not None and card.level <= 4):
        raw_cost_flat += calculate_stat_opportunity_cost(card)

    # P22: extra_deck_slot_cost
    if (card.card_type == CardType.MONSTER
        and card.monster_type in {
            MonsterType.FUSION, MonsterType.SYNCHRO,
            MonsterType.XYZ, MonsterType.LINK
        }):
        raw_cost_flat += calculate_extra_deck_slot_cost(card)

    # P56-FIX-4: named_card_slot_cost
    if deck is not None:
        from scoring.icp import scope_driven_named_card_requirement
        scope_named_req = scope_driven_named_card_requirement(card, deck)
        raw_cost_flat += scope_named_req.get('slot_cost', 0.0)

    # ========== 5. 总成本 ==========
    total_cost += raw_cost_flat

    if total_cost < 0.1:
        total_cost = 0.1

    # ========== 6. EFF = raw_benefit / total_cost × 2, clamp to 0~10 ==========
    efficiency = raw_benefit / total_cost
    eff = min(efficiency * 2.0, 10)

    return round(clamp(eff, 0, 10), 1)


def _calculate_icp_raw(card: Card, deck: list[Card] | None = None) -> float:
    """计算未缩放的ICP raw值"""
    from scoring.icp import calculate_icp
    from probability_tables import ICP_SCALE_FACTOR
    icp = calculate_icp(card, deck)
    return max(icp / ICP_SCALE_FACTOR, 0.5)


# ===== 补充5: 同等级ATK/DEF期望偏差quality修正 =====
