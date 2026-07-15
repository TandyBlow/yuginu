"""
scoring/eff.py — D₅ 性价比 (Efficiency)
衡量卡片收益与成本的比值。

EFF = (ICP_raw × delay_discount) / (显式cost + 隐性cost + raw_cost_flat)
"""

import re
from typing import Optional

from model.card import Card, CardType, MonsterType, TrapType, TriggerCondition
from utils import clamp, converge_factor_for_threshold
from probability_tables import STAT_EXPECT


# ============================================================
# 公用工具
# ============================================================

def count_cards_by_type(deck: list[Card], card_types: list[str]) -> int:
    """统计D中特定类型的卡数"""
    return sum(1 for c in deck if c.card_type in card_types)


def count_cards_by_continuous_st(deck: list[Card]) -> int:
    """统计D中永续魔法·陷阱卡数（近似）"""
    count = 0
    for c in deck:
        text = (c.effect_text or '') + (getattr(c, 'pendulum_effect', '') or '')
        if '永续' in text and (c.card_type in (CardType.SPELL, CardType.TRAP)):
            count += 1
    return count


# ============================================================
# 延迟收益折现（P13修复）
# ============================================================

def _calculate_delay_discount(card: Card) -> float:
    """计算延迟收益折现因子

    spec §7 lines 13093-13103:
      - AUTO_APPLY_FLAG_THEN_TRIGGER → 0.85
      - 遗言类触发（ON_SENT_TO_GY / ON_DESTROYED / ON_BANISHED / ON_LEAVE_FIELD / ON_TRIBUTED）→ 0.90
      - ON_END_PHASE + 需前置事件 → 0.85
    """
    delay_discount = 1.0
    for eff in card.effects:
        tc = eff.trigger_condition
        if tc == TriggerCondition.AUTO_APPLY_FLAG_THEN_TRIGGER:
            delay_discount = min(delay_discount, 0.85)
        if tc in {
            TriggerCondition.ON_SENT_TO_GY,
            TriggerCondition.ON_DESTROYED,
            TriggerCondition.ON_BANISHED,
            TriggerCondition.ON_LEAVE_FIELD,
            TriggerCondition.ON_TRIBUTED,
        }:
            delay_discount = min(delay_discount, 0.90)
        if tc == TriggerCondition.ON_END_PHASE:
            # 若需前置事件（如送墓标记），保守取0.85
            delay_discount = min(delay_discount, 0.85)
    return delay_discount


# ============================================================
# P52-FIX-5: conditional_cost_penalty（成本可实现性折扣·加法模型）
# ============================================================

def estimate_scope_field_availability(scope, deck: list[Card] | None) -> float:
    """从单个scope条件估算场上满足该条件的概率

    spec §3.2.2 P52-FIX-3/10 框架
    """
    if deck is None or len(deck) == 0:
        return 0.50
    # CARD_TYPE scope
    if scope.scope_type == "CARD_TYPE":
        target_types = {"CONTINUOUS_SPELL", "CONTINUOUS_TRAP", "CONTINUOUS_ST"}
        if scope.value in target_types:
            cont_count = count_cards_by_continuous_st(deck)
            # 密度->availability: 0→0.15, 3→0.50, 6→0.80, 10+→0.95
            avail = min(0.95, 0.15 + cont_count * 0.10)
            return avail
        if scope.value == "SPELL":
            spell_count = sum(1 for c in deck if c.card_type == CardType.SPELL)
            return min(0.95, 0.20 + spell_count * 0.02)
        if scope.value == "TRAP":
            trap_count = sum(1 for c in deck if c.card_type == CardType.TRAP)
            return min(0.95, 0.20 + trap_count * 0.02)
        if scope.value == "MONSTER":
            monster_count = sum(1 for c in deck if c.card_type == CardType.MONSTER)
            return min(0.95, 0.30 + monster_count * 0.01)
        return 0.60
    # BATTLE_POSITION scope
    if scope.scope_type == "BATTLE_POSITION":
        # 表侧表示通常较易满足
        if scope.value == "FACEUP":
            return 0.80
        return 0.50
    # LOCATION scope (FIELD / GY / HAND / DECK)
    if scope.scope_type == "LOCATION":
        if scope.value == "FIELD":
            return 0.80
        if scope.value == "GY":
            return 0.70
        if scope.value == "HAND":
            return 0.90
        if scope.value == "DECK":
            return 0.60
        return 0.70
    # 默认保守估计
    return 0.50


def estimate_cost_availability(cost_atom, deck: list[Card] | None) -> float:
    """从scope_constraints估算成本目标的可得性

    spec §7 lines 13157-13183
    """
    if not cost_atom.scope_constraints or len(cost_atom.scope_constraints) == 0:
        # 无scope约束→总是可支付（如COST_DISCARD：只要手上有卡→availability=1.0）
        return 1.0

    availability = 1.0
    for sc in cost_atom.scope_constraints:
        sc_avail = estimate_scope_field_availability(sc, deck)
        availability *= sc_avail

    # 特殊类型上调
    if cost_atom.type == "COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY":
        if deck is not None:
            continuous_count = count_cards_by_continuous_st(deck)
        else:
            continuous_count = 0
        if continuous_count >= 7:
            availability = min(0.95, availability * 1.5)
        elif continuous_count >= 4:
            availability = min(0.90, availability * 1.3)

    return min(0.95, max(0.10, availability))


def calculate_conditional_cost_penalty(card: Card, deck: list[Card] | None) -> float:
    """计算cost动作的"条件可实现性惩罚"——加法模型（P52-FIX-5）

    spec §7 lines 13138-13155
    conditional_cost_penalty = Σ(cost_effective × (1 - availability_factor))
    """
    total_penalty = 0.0
    for eff in card.effects:
        for cost_atom in eff.costs:
            base_cost = abs(cost_atom.value)
            availability = cost_atom.availability_factor
            if availability is None:
                availability = estimate_cost_availability(cost_atom, deck)
            conditional_penalty = base_cost * (1.0 - availability)
            # synergy_rebate折扣
            synergy_rebate = cost_atom.synergy_rebate if cost_atom.synergy_rebate else 0.0
            conditional_penalty *= (1.0 - synergy_rebate * 0.5)
            total_penalty += conditional_penalty
    return total_penalty


# ============================================================
# P50-FIX-4: calculate_summon_rule_cost（SUMMON_RULE成本）
# ============================================================

def extract_summon_rule_text(card: Card) -> str:
    """提取SUMMON_RULE的文本部分"""
    for eff in card.effects:
        if eff.trigger_condition == TriggerCondition.SUMMON_RULE:
            return eff.effect_text or ''
    return ''


def calculate_summon_rule_cost(card: Card, deck: list[Card] | None) -> float:
    """计算SUMMON_RULE中资源消耗的EFF成本

    spec §7 P50-FIX-4
    """
    if deck is None:
        return 0.0
    sr_text = extract_summon_rule_text(card)
    if not sr_text:
        return 0.0

    cost = 0.0
    # 模式1："从手卡·卡组把1只「XX」除外"→COST_BANISH_FROM_DECK_NAMED
    m = re.search(r'从(?:手卡·卡组|卡组)把(\d+)只「([^」]+)」除外', sr_text)
    if m:
        card_name = m.group(2)
        target_count = sum(1 for c in deck if c.name == card_name)
        if target_count == 0:
            cost += 5.0
        elif target_count == 1:
            cost += 3.5
        else:
            cost += 2.0
    # 模式2："从手卡把1只「XX」送去墓地"
    if re.search(r'从手卡把(\d+)只「([^」]+)」送去墓地', sr_text):
        cost += 2.0
    # 模式3："把自己墓地X只「XX」除外"
    if re.search(r'把自己墓地的.{0,10}「([^」]+)」除外', sr_text):
        cost += 1.5
    # 模式4：COST_TRIBUTE_THRESHOLD已有icp计分，这里仅叠加卡位成本
    if '解放' in sr_text or 'COST_TRIBUTE' in sr_text:
        cost += 1.0
    return cost


# ============================================================
# P40-2: calculate_stat_opportunity_cost（通常怪兽stat机会成本）
# ============================================================

def calculate_stat_opportunity_cost(card: Card) -> float:
    """计算通常怪兽的stat机会成本——用低ATK怪兽占通召权的机会损失

    spec §7 P40-2
    """
    if card.monster_type != MonsterType.NORMAL:
        return 0.0
    level = card.level or 4
    expected_atk, expected_def = STAT_EXPECT.get(level, (1700, 1400))
    atk = card.atk or 0
    def_val = card.def_value or 0

    atk_gap = max(0, expected_atk - atk) / max(expected_atk, 1)
    def_gap = max(0, expected_def - def_val) / max(expected_def, 1)

    composite_gap = 0.7 * atk_gap + 0.3 * def_gap
    return min(0.8, composite_gap * 1.0)


# ============================================================
# P22: calculate_extra_deck_slot_cost（额外卡组卡位成本）
# ============================================================

def calculate_extra_deck_slot_cost(card: Card) -> float:
    """根据素材泛用性区分额外卡组卡位成本

    spec §7 P22
    """
    spec_val = 0.5
    if hasattr(card, 'material_requirement') and card.material_requirement is not None:
        spec_val = card.material_requirement.material_specificity
    if spec_val >= 0.80:
        return 0.30
    elif spec_val >= 0.60:
        return 0.40
    elif spec_val >= 0.40:
        return 0.50
    elif spec_val >= 0.20:
        return 0.60
    else:
        return 0.70


# ============================================================
# P37: tribute_cost_for_normal_summon（通常召唤祭品成本）
# ============================================================

def _calculate_tribute_cost(card: Card) -> float:
    """计算通常召唤所需的祭品成本"""
    if not (card.card_type == CardType.MONSTER and card.requires_normal_summon):
        return 0.0
    level = card.level or 0
    if level >= 10:
        cost = 3.0
    elif level >= 7:
        cost = 2.0
    elif level >= 5:
        cost = 1.0
    else:
        cost = 0.0
    # 若有祭品倍化效果 → 成本减半
    for eff in card.effects:
        for atom in eff.atoms:
            if atom.type in ("TRIBUTE_SUBSTITUTE_DOUBLE", "USE_FACILITATION"):
                cost *= 0.5
                break
    return cost


# ============================================================
# P17: trap_retention_cost / monster_hand_retention_cost
# ============================================================

def _calculate_trap_retention_cost(card: Card) -> float:
    """计算陷阱卡手卡留存成本

    spec §7 lines 13326-13350
    """
    if card.card_type != CardType.TRAP:
        return 0.0
    cost = 0.3  # 基础留存成本
    for eff in card.effects:
        tc = eff.trigger_condition
        if tc == TriggerCondition.ON_DAMAGE_STEP:
            cost += 0.2
        if tc == TriggerCondition.ON_BATTLE_PHASE:
            cost += 0.1
        # OPPONENT_TURN 约束
        if hasattr(eff, 'trigger_constraint') and eff.trigger_constraint == "OPPONENT_TURN":
            cost += 0.1
    # 反击陷阱→留存成本低
    if card.trap_type == TrapType.COUNTER:
        cost *= 0.3
    # "可以从手卡发动"→不留存期
    has_hand_trap = any(
        '可以从手卡' in (eff.effect_text or '') for eff in card.effects
    )
    if has_hand_trap:
        cost = 0.0
    return cost


def _calculate_monster_hand_retention_cost(card: Card) -> float:
    """计算怪兽手卡留存成本（P17修复）

    spec §7 lines 13354-13380
    """
    if card.card_type != CardType.MONSTER:
        return 0.0
    cost = 0.0
    for eff in card.effects:
        tc = eff.trigger_condition
        if tc in {
            TriggerCondition.ON_RITUAL_SUMMON,
        }:
            cost += 0.50
        elif tc in {
            TriggerCondition.ON_SYNCHRO_SUMMON,
            TriggerCondition.ON_FUSION_SUMMON,
        }:
            cost += 0.35
        elif tc in {
            TriggerCondition.ON_XYZ_SUMMON,
            TriggerCondition.ON_PENDULUM_SUMMON,
        }:
            cost += 0.25
        elif tc == TriggerCondition.ON_LINK_SUMMON:
            cost += 0.15
        elif tc == TriggerCondition.ON_SPECIAL_SUMMON:
            cost += 0.10
        # "时"（WHEN）→可能卡时点→留存期更长
        if hasattr(eff, 'timing_word') and eff.timing_word == "WHEN":
            cost += 0.10
    # IGNITION_FROM_HAND（TriggerCondition）/ SS_SELF_FROM_HAND（AtomType）→ 可主动出场，留存成本归零
    for eff in card.effects:
        if eff.trigger_condition == TriggerCondition.IGNITION_FROM_HAND:
            return 0.0
        for atom in eff.atoms:
            if atom.type == "SS_SELF_FROM_HAND":
                return 0.0
    return cost


# ============================================================
# 主函数：EFF计算
# ============================================================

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

def calculate_quality_multiplier(atk: int | None, def_val: int | None, level: int | None) -> float:
    """补充5: 基于同等级期望偏差的quality修正"""
    from probability_tables import EXPECTED_STATS_BY_LEVEL
    if level is None or level not in EXPECTED_STATS_BY_LEVEL:
        return 1.0
    exp_atk, exp_def = EXPECTED_STATS_BY_LEVEL[level]

    atk_dev = ((atk or 1500) - exp_atk) / max(exp_atk, 1)
    def_dev = ((def_val or 1500) - exp_def) / max(exp_def, 1)

    # ATK权重0.65（攻击表示更频繁），DEF权重0.35
    composite_dev = 0.65 * atk_dev + 0.35 * def_dev
    quality = 1.0 + composite_dev * 0.5

    return clamp(quality, 0.6, 1.4)
