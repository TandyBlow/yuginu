from model.card import get_trigger_condition, iter_effect_groups_full, meta_value

"""_efficiency — 由 scoring/eff.py 拆出"""

from database.card_db import TYPE_MONSTER
import re
from typing import Optional


from model.card import Card, TriggerCondition, ROW_MAIN
from database.card_db import TYPE_NORMAL, TYPE_FUSION, TYPE_SYNCHRO, TYPE_XYZ, TYPE_LINK
from utils import clamp
from probability_tables import STAT_EXPECT

from ._delay import _calculate_delay_discount
from ._summon_rule import calculate_summon_rule_cost
from ._retention import (_calculate_tribute_cost, _calculate_trap_retention_cost, _calculate_monster_hand_retention_cost)
from ._stat_costs import calculate_stat_opportunity_cost, calculate_extra_deck_slot_cost
from scoring.icp._cost import _sum_cost_card_advantage, _has_unpayable_cost
from scoring.icp._named_recompute import recompute_deckbuilding_availability_from_deck

def calculate_efficiency(card: Card, icp_raw: float, deck: list[Card] | None = None) -> float:
    """计算D₅ EFF (0~10)

    spec §7 lines 13080-13201:
      EFF = clamp((raw_benefit × delay_discount) / max(raw_cost, 0.1) × 2, 0, 10)

    raw_cost 包含：
      - 基础卡位机会成本（1）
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

    # P56-FIX-1: 用 D 实算 deckbuilding_availability。原在 score_card 前奏调用（分维度前），
    # 唯一消费者是下方 _has_unpayable_cost 闸门，故内聚到本维度开头（decisions.md 2026-08-14）。
    if deck:
        recompute_deckbuilding_availability_from_deck(card, deck)

    # ========== 1. 收益 ==========
    # icp_raw is passed from caller per spec signature calculate_efficiency(C, icp_raw)

    # cost 已从 ICP 移出（framework/decisions.md）：ICP 为纯动作价值，cost 卡差在此进分子。
    # raw_benefit = ICP_raw(动作价值) + Σ cost 卡差（有符号，当前数据多为负）→ 净卡差
    cost_advantage = _sum_cost_card_advantage(card, deck)
    raw_benefit_base = icp_raw + cost_advantage

    # 供不起的 cost（指名/带 scope cost 在 D 中缺席，deckbuilding_availability == 0）→ 效果价值归零（死卡）
    # 语义：付不起 ≠ 成本更大，付不起 = 效果发不出来 = 价值归零，而非"成本折扣/加罚"。
    if _has_unpayable_cost(card):
        raw_benefit_base = 0.0

    # P13: 延迟收益折现
    delay_discount = _calculate_delay_discount(card)
    raw_benefit = raw_benefit_base * delay_discount

    # ========== 2. 显式cost（已由ICP分子扣除，此处不再重复计入分母） ==========
    # §7 L13183-13185: COST_DISCARD/COST_TRIBUTE/COST_LP/COST_DESTROY_SELF/
    #   COST_BANISH_SELF/COST_DETACH_XYZ_MATERIAL 等已在 ICP_raw 中作为 cost_atom 扣分，
    #   分母只体现 ICP 未覆盖的成本（通召权/自肃/卡位/conditional_cost_penalty 等）。
    total_cost = 0.0

    # ========== 3. 隐性cost：额外卡组出场成本 ==========
    # 额外卡 2.5 基准：框架 calculate_extra_deck_slot_cost 仅给卡位竞争（0.30~0.70），
    # 未覆盖"素材消耗 + 额外卡组稀缺位"负担，代码以 2.5 基准补齐。
    # 注意：slot_cost（calculate_extra_deck_slot_cost）只在 §4 raw_cost_flat 计入一次，
    # 避免重复计数。
    implicit_cost = 0.0
    # 额外卡组出场成本（素材消耗 + 额外卡组稀缺位负担）
    if card.ctype & TYPE_MONSTER and card.ctype & (TYPE_FUSION | TYPE_SYNCHRO | TYPE_XYZ | TYPE_LINK):
        implicit_cost += 2.5

    total_cost += implicit_cost

    # ========== 4. raw_cost_flat：spec §7 平加项 ==========

    # 基础卡位机会成本
    raw_cost_flat = 1.0

    # 注意：conditional_cost_penalty（P52-FIX-5）已移除——availability 归 EFF 分子闸门，
    # cost 卡差已进分子，EFF 分母不再重复计（framework/decisions.md）。

    # P50-FIX-4: summon_rule_cost——只对 Type 2 INHERENT_SUMMON（含玩家动作/cost 的固有自召）
    # 叠加召唤成本；Type 1 SUMMON_RULE 纯限制声明无 cost，且迁为声明原子后不再出现在 row1。
    # 2026-08-13 修复：原 gate 只判 SUMMON_RULE、漏 INHERENT_SUMMON，而 calculate_summon_rule_cost
    # 内部 extract_summon_rule_cost 却认 INHERENT_SUMMON——结果 INHERENT_SUMMON 卡的召唤成本
    # 从未计入 EFF 分母（framework/audit 发现）。迁移后统一判 INHERENT_SUMMON。
    has_summon_rule = any(
        get_trigger_condition(full) == TriggerCondition.INHERENT_SUMMON for _, full, _ in iter_effect_groups_full(card, ROW_MAIN)
    )
    if has_summon_rule:
        raw_cost_flat += calculate_summon_rule_cost(card, deck)

    # §4.3: lock_penalty_normalized（自肃惩罚）
    if deck is not None and any(True for i in range(3) for _ in iter_effect_groups_full(card, i)):
        from scoring.acc import _calculate_lock_opportunity_cost
        raw_cost_flat += clamp(_calculate_lock_opportunity_cost(card, deck), 0.0, 3.0)

    # is_one_time_use——检查card是否有效果被标记为一次性使用
    if any(bool(meta_value(full, 'ONE_TIME_USE', False)) for m, full, _atoms in iter_effect_groups_full(card, ROW_MAIN)):
        raw_cost_flat += 0.5

    # trap_retention_cost
    raw_cost_flat += _calculate_trap_retention_cost(card)

    # monster_hand_retention_cost
    raw_cost_flat += _calculate_monster_hand_retention_cost(card)

    # P37: tribute_cost_for_normal_summon
    raw_cost_flat += _calculate_tribute_cost(card)

    # P40-2: stat_opportunity_cost
    if (card.ctype & TYPE_NORMAL
        and card.clevel is not None and card.clevel <= 4):
        raw_cost_flat += calculate_stat_opportunity_cost(card)

    # P22: extra_deck_slot_cost
    if (card.ctype & TYPE_MONSTER
        and card.ctype & (TYPE_FUSION | TYPE_SYNCHRO | TYPE_XYZ | TYPE_LINK)):
        raw_cost_flat += calculate_extra_deck_slot_cost(card)

    # P56-FIX-4: named_card_slot_cost（保留：进 EFF 分母）
    if deck is not None:
        from scoring.icp import named_card_slot_cost
        raw_cost_flat += named_card_slot_cost(card, deck)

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
