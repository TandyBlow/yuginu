"""
scoring/eff.py — D₅ 性价比 (Efficiency)
衡量卡片收益与成本的比值。

EFF = ICP_raw / (显式cost + 隐性cost)
"""

from model.card import Card, CardType, MonsterType
from utils import clamp


def calculate_efficiency(card: Card) -> float:
    """计算D₅ EFF (0~10)
    P52-FIX-5: EFF分母纳入conditional_cost_penalty
    cost_effective × (1 - availability_factor)
    """
    
    # 总的显式cost
    total_cost = 0.0
    
    all_effects = list(card.effects) + list(card.pendulum_effects)
    for eff in all_effects:
        for cost in eff.costs:
            cost_weights = {
                "COST_TRIBUTE": 1.5, "COST_DISCARD": 1.0,
                "COST_SEND_TO_GY": 1.0, "COST_BANISH": 1.5,
                "COST_LP": 0.001,  # 每1 LP = 0.001
                "COST_DETACH_XYZ_MATERIAL": 0.8,
                "COST_RETURN_TO_HAND": 1.2,
                "COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY": 2.0,
            }
            raw_cost = cost_weights.get(cost.type, 0.5) * cost.quantity
            # P52-ARCH-1: cost_effective（含condition_rarity和synergy_rebate修正）
            cost_effective = raw_cost * (1.0 + cost.condition_rarity_penalty) * (1.0 - min(cost.synergy_rebate, 0.40))
            # P52-FIX-5: conditional_cost_penalty
            # 反映"成本不是随时可支付"的经济代价
            # 注：公式使用cost_effective（含所有修正）而非raw_cost
            if cost.availability_factor < 1.0:
                conditional_penalty = cost_effective * (1.0 - cost.availability_factor)
                cost_effective += conditional_penalty
            total_cost += cost_effective
    
    # 隐性cost：通召权消耗
    if card.card_type == CardType.MONSTER and card.level and card.level <= 4:
        implicit_cost = 0.5  # 一次通召权的隐性成本
    elif card.card_type == CardType.MONSTER and card.level and card.level >= 5:
        implicit_cost = 2.0  # 上级召唤隐性成本
    else:
        implicit_cost = 0.0
    
    # P47-SYSFIX-GAP18: 额外卡组出场成本计入EFF分母
    if card.card_type == CardType.MONSTER and card.monster_type in (
        MonsterType.FUSION, MonsterType.SYNCHRO, MonsterType.XYZ, MonsterType.LINK
    ):
        # 素材消耗的隐性成本（至少2张素材 → 等价于2张手卡资源的投入）
        extra_deck_cost = 2.5  # 基础：2张素材≈2.5手卡资源
        # 额外卡组卡位机会成本
        extra_deck_cost += 0.3  # 1/15额外卡组位的占用
        implicit_cost += extra_deck_cost
    
    total_cost += implicit_cost
    
    # 收益：ICP raw（未缩放到0~10前的值）
    icp_raw = _calculate_icp_raw(card)
    
    if total_cost < 0.5:
        total_cost = 0.5  # 最低成本
    
    efficiency = icp_raw / total_cost
    # 映射到 0~10
    eff = min(efficiency * 2.0, 10)
    
    return round(clamp(eff, 0, 10), 1)


def _calculate_icp_raw(card: Card) -> float:
    """计算未缩放的ICP raw值
    
    通过ICP_SCALE_FACTOR反推calculate_icp的原始值，
    用于EFF分母中的收益计算，与calculate_icp保持完全一致的组件覆盖。
    """
    from scoring.icp import calculate_icp
    from probability_tables import ICP_SCALE_FACTOR
    icp = calculate_icp(card)
    return max(icp / ICP_SCALE_FACTOR, 0.5)
