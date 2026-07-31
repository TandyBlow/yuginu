"""_efficiency — 由 scoring/eff.py 拆出"""

import re
from typing import Optional

from model.card import Card, CardType, MonsterType, TrapType, TriggerCondition
from utils import clamp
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

    # §7 L13182: ICP_raw 中已扣费用（cost_atom 为负值），需从分子剔除避免双重扣分。
    # ICP_raw_ex_cost = ICP_raw - Σ(cost_atom.value)。
    # ICP的cost扣减已在calculate_icp中累计到card.icp_cost_total（负值），分子加回。
    cost_deduction = getattr(card, 'icp_cost_total', 0.0)
    raw_benefit_base = icp_raw - cost_deduction  # 加回已扣cost（cost_deduction为负→实际为加）

    # P13: 延迟收益折现
    delay_discount = _calculate_delay_discount(card)
    raw_benefit = raw_benefit_base * delay_discount

    # ========== 2. 显式cost（已由ICP分子扣除，此处不再重复计入分母） ==========
    # §7 L13183-13185: COST_DISCARD/COST_TRIBUTE/COST_LP/COST_DESTROY_SELF/
    #   COST_BANISH_SELF/COST_DETACH_XYZ_MATERIAL 等已在 ICP_raw 中作为 cost_atom 扣分，
    #   分母只体现 ICP 未覆盖的成本（通召权/自肃/卡位/conditional_cost_penalty 等）。
    total_cost = 0.0

    # ========== 3. 隐性cost：通召权消耗 ==========
    # 框架 §7 对通召仅给 1.0 平加 + P37 祭品成本（Lv5+ 1.0/2.0/3.0）。
    # 代码在此补充分档：Lv≤4 占通召权 +0.5、Lv≥5 +2.0——反映上级怪兽
    # "通召权被占 + 祭品消耗"之外，高星卡还需要更多准备回合/配合的额外负担
    # （框架留白，代码补全建模）。
    # 额外卡 2.5 基准：框架 calculate_extra_deck_slot_cost 仅给卡位竞争（0.30~0.70），
    # 未覆盖"素材消耗 + 额外卡组稀缺位"负担，代码以 2.5 基准补齐。
    # 注意：slot_cost（calculate_extra_deck_slot_cost）只在 §4 raw_cost_flat 计入一次，
    # 避免重复计数。
    if not card.requires_normal_summon:
        implicit_cost = 0.0
    elif card.card_type == CardType.MONSTER and card.level and card.level <= 4:
        implicit_cost = 0.5
    elif card.card_type == CardType.MONSTER and card.level and card.level >= 5:
        implicit_cost = 2.0
    else:
        implicit_cost = 0.0

    # 额外卡组出场成本（素材消耗 + 额外卡组稀缺位负担）
    if card.card_type == CardType.MONSTER and card.monster_type in (
        MonsterType.FUSION, MonsterType.SYNCHRO, MonsterType.XYZ, MonsterType.LINK
    ):
        implicit_cost += 2.5

    total_cost += implicit_cost

    # ========== 4. raw_cost_flat：spec §7 平加项 ==========

    # 基础卡位机会成本
    raw_cost_flat = 1.0

    # 通召权占用（§7: 1.0 平加一次，唯一通召成本项）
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
