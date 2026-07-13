"""
scoring/eff.py — D₅ 性价比 (Efficiency)
衡量卡片收益与成本的比值。

EFF = ICP_raw / (显式cost + 隐性cost)
"""

from model.card import Card, CardType
from probability_tables import clamp
from scoring.icp import calculate_icp


def calculate_efficiency(card: Card) -> float:
    """计算D₅ EFF (0~10)"""
    
    # 总的显式cost
    total_cost = 0.0
    
    for eff in card.effects:
        for cost in eff.costs:
            cost_weights = {
                "COST_TRIBUTE": 1.5, "COST_DISCARD": 1.0,
                "COST_SEND_TO_GY": 1.0, "COST_BANISH": 1.5,
                "COST_LP": 0.001,  # 每1 LP = 0.001
                "COST_DETACH_XYZ_MATERIAL": 0.8,
                "COST_RETURN_TO_HAND": 1.2,
            }
            total_cost += cost_weights.get(cost.type, 0.5) * cost.quantity
    
    # 隐性cost：通召权消耗
    if card.card_type == CardType.MONSTER and card.level and card.level <= 4:
        implicit_cost = 0.5  # 一次通召权的隐性成本
    elif card.card_type == CardType.MONSTER and card.level and card.level >= 5:
        implicit_cost = 2.0  # 上级召唤隐性成本
    else:
        implicit_cost = 0.0
    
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
    """计算未缩放的ICP raw值（复用ICP逻辑）"""
    from scoring.icp import _calculate_effect_icp
    total = 0.0
    for eff in card.effects:
        total += _calculate_effect_icp(eff, card)
    return max(total, 0.5)
