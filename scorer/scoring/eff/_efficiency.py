"""scoring.eff._efficiency — D5 EFF 主计算:性价比 = 净收益 / 总成本。

    EFF = clamp( 净收益 × 延迟折现 / max(总成本, 0.1) × 2, 0, 10 )

分子:
  净收益 = ICP_raw + Σcost卡差(ICP 为纯动作价值,cost 卡差在此进分子,有符号)。
  付不起的 cost → 净收益归零:付不起 ≠ 成本更大,是效果根本发不出来(死卡),
  而非"成本折扣/加罚"。两种载体同一裁决——COSTS 原子(_has_unpayable_cost)与
  固有自召指名代价(_inherent_summon_unpayable)。
分母(只收 ICP 未覆盖的成本;显式 cost 原子已在分子扣过,不重复计):
  隐性 = 额外卡组出场负担(素材消耗+稀缺位)
  平加 = 基础卡位 1.0 + 固有自召召唤资源 + 自肃锁(封顶) + 一次性使用
         + 陷阱/怪兽手卡留存 + 通召祭品 + 白板属性机会成本 + 额外卡组卡位 + 指名卡位
调参常数全部在 probability_tables/eff_costs;本文件不含魔法数。
"""

from database.card_db import (TYPE_MONSTER, TYPE_NORMAL,
                              TYPE_FUSION, TYPE_SYNCHRO, TYPE_XYZ, TYPE_LINK)
from model.card import (Card, TriggerCondition, ROW_MAIN, ROW_PENDULUM,
                        iter_effect_groups_full, get_trigger_condition, meta_value)
from utils import clamp
from probability_tables import (
    EXTRA_DECK_IMPLICIT_COST, BASE_CARD_SLOT_COST, ONE_TIME_USE_COST,
    LOCK_PENALTY_CAP, TOTAL_COST_FLOOR, EFF_RATIO_MULTIPLIER, ICP_RAW_FLOOR,
)

from scoring.icp import calculate_icp, icp_to_raw, named_card_slot_cost
from scoring.icp._cost import _sum_cost_card_advantage, _has_unpayable_cost
from scoring.icp._named_recompute import recompute_deckbuilding_availability_from_deck
# eff→acc 单向依赖(acc 不得反向 import eff,出环即架构破损)
from scoring.acc import _calculate_lock_opportunity_cost

from ._delay import _calculate_delay_discount
from ._summon_rule import calculate_summon_rule_cost, _inherent_summon_unpayable
from ._retention import (_calculate_tribute_cost, _calculate_trap_retention_cost,
                         _calculate_monster_hand_retention_cost)
from ._stat_costs import calculate_stat_opportunity_cost, calculate_extra_deck_slot_cost


def calculate_efficiency(card: Card, icp_raw: float, deck: list[Card] | None = None) -> float:
    """计算 D5 EFF (0~10)。icp_raw 由调用方传入(score_card / iterative),避免重复计算。"""
    # deckbuilding_availability 的唯一消费者是 _has_unpayable_cost 闸门,内聚在此按 D 实算
    if deck:
        recompute_deckbuilding_availability_from_deck(card, deck)

    # ========== 分子:净收益 ==========
    cost_advantage = _sum_cost_card_advantage(card, deck)
    raw_benefit_base = icp_raw + cost_advantage
    if _has_unpayable_cost(card) or _inherent_summon_unpayable(card, deck):
        raw_benefit_base = 0.0  # 死卡闸门(COSTS 原子与固有自召指名代价,同一裁决)
    raw_benefit = raw_benefit_base * _calculate_delay_discount(card)

    # ========== 分母:结构事实单遍收集 ==========
    # has_summon_rule / one_time_use 只看主效果行;has_any_effect 覆盖 声明行+主行+灵摆行
    has_summon_rule = False
    is_one_time_use = False
    has_any_effect = False
    for row_idx in (0, ROW_MAIN, ROW_PENDULUM):
        for _, full, _atoms in iter_effect_groups_full(card, row_idx):
            has_any_effect = True
            if row_idx == ROW_MAIN:
                if get_trigger_condition(full) == TriggerCondition.INHERENT_SUMMON:
                    has_summon_rule = True
                if bool(meta_value(full, 'ONE_TIME_USE', False)):
                    is_one_time_use = True

    # ========== 分母:隐性成本 + 平加项(累加顺序保持与分数逐位一致) ==========
    total_cost = 0.0
    # 额外卡组出场成本(素材消耗 + 额外卡组稀缺位负担)
    implicit_cost = 0.0
    if card.ctype & TYPE_MONSTER and card.ctype & (TYPE_FUSION | TYPE_SYNCHRO | TYPE_XYZ | TYPE_LINK):
        implicit_cost += EXTRA_DECK_IMPLICIT_COST
    total_cost += implicit_cost

    raw_cost_flat = BASE_CARD_SLOT_COST
    # 固有自召召唤资源成本:只对 Type 2 INHERENT_SUMMON 叠加(Type 1 声明原子不在 row1)
    if has_summon_rule:
        raw_cost_flat += calculate_summon_rule_cost(card, deck)
    # 自肃锁惩罚:借 ACC 锁机会成本,封顶;无任何效果的卡不适用
    if deck is not None and has_any_effect:
        raw_cost_flat += clamp(_calculate_lock_opportunity_cost(card, deck), 0.0, LOCK_PENALTY_CAP)
    if is_one_time_use:
        raw_cost_flat += ONE_TIME_USE_COST
    raw_cost_flat += _calculate_trap_retention_cost(card)
    raw_cost_flat += _calculate_monster_hand_retention_cost(card)
    raw_cost_flat += _calculate_tribute_cost(card)
    if (card.ctype & TYPE_NORMAL
        and card.clevel is not None and card.clevel <= 4):
        raw_cost_flat += calculate_stat_opportunity_cost(card)
    if (card.ctype & TYPE_MONSTER
        and card.ctype & (TYPE_FUSION | TYPE_SYNCHRO | TYPE_XYZ | TYPE_LINK)):
        raw_cost_flat += calculate_extra_deck_slot_cost(card)
    if deck is not None:
        raw_cost_flat += named_card_slot_cost(card, deck)
    total_cost += raw_cost_flat

    if total_cost < TOTAL_COST_FLOOR:
        total_cost = TOTAL_COST_FLOOR

    # ========== EFF = 净收益 / 总成本 × 2, clamp 0~10 ==========
    efficiency = raw_benefit / total_cost
    eff = min(efficiency * EFF_RATIO_MULTIPLIER, 10)

    return round(clamp(eff, 0, 10), 1)


def _calculate_icp_raw(card: Card, deck: list[Card] | None = None) -> float:
    """未缩放 ICP raw,下限 ICP_RAW_FLOOR。

    与 score_card 传入 EFF 的 raw 不同:本函数带下限,是 ACC 低价值折扣路径
    (原 _isd_calc 语义)的入口;现场调试脚本(_tmp_acc_breakdown 等)也在用。
    """
    return max(icp_to_raw(calculate_icp(card, deck)), ICP_RAW_FLOOR)
