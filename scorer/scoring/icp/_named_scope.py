"""_named_scope — 由 icp.py 拆出(含 calculate_effect_icp 手术产物)"""

from typing import Dict, List, Set

from model.card import (
    Card,
    declaration_names, ROW_MAIN,
)




def scope_driven_named_card_requirement(card: Card, deck: List[Card]) -> dict:
    """P56-FIX-4: 因效果scope指名特定卡名产生的隐式卡组建设成本
    
    区别于SUMMON_RULE中的显式named_card_must_include（硬出场条件），
    此类型覆盖因效果文本中用「卡名」指代了特定卡而在客观上向卡组施加的隐含投入要求。
    
    特征：(a) 效果本身是optional（不是SUMMON_RULE硬约束）
          (b) 效果文本中用「卡名」精确指代特定卡
          (c) 若这些指名卡片不在D中，该卡价值急剧下降
    
    返回: {'penalty': float, 'named_cards_missing': List[str], 'slot_cost': float}
    """
    named_card_reqs: Dict[str, float] = {}  # 卡名→依赖度
    
    # 扫描所有效果的scope中的EXACT_NAME引用
    for effect in card.ceffects[ROW_MAIN]:
        # effect scope中的指名卡
        for atom in effect.atoms:
            for scopes in atom.scopes_groups:
                for scope in scopes:
                    if scope.scope_type == "EXACT_NAME":
                        val = atom.base_value if atom.base_value != 0.0 else 0.5
                        named_card_reqs[scope.value] = named_card_reqs.get(scope.value, 0.0) + val
        # cost scope中的指名卡
        for cost in effect.costs:
            if cost.scope and cost.scope.scope_type == "EXACT_NAME":
                named_card_reqs[cost.scope.value] = named_card_reqs.get(cost.scope.value, 0.0) + 1.0
            for sc in cost.scope_constraints:
                if sc.scope_type == "EXACT_NAME":
                    named_card_reqs[sc.value] = named_card_reqs.get(sc.value, 0.0) + 1.0
    
    # SUMMON_RULE中的指名卡从named_references提取（已在card.declaration_atoms的NAME_REFERENCE中）
    for ref_name in declaration_names(card, "NAME_REFERENCE"):
        named_card_reqs[ref_name] = named_card_reqs.get(ref_name, 0.0) + 1.5
    
    if not named_card_reqs:
        return {'penalty': 0.0, 'named_cards_missing': [], 'slot_cost': 0.0}
    
    # 检查D中是否投入了这些指名卡
    penalty = 0.0
    slot_cost = 0.0
    missing = []
    
    for card_name, dependency in named_card_reqs.items():
        count_in_D = sum(1 for c in deck if c.cname == card_name)
        if count_in_D == 0:
            # 完全不投入→效果贡献几乎归零
            # penalty = ICP × (1 - deckbuilding_availability) ≈ ICP × 1.0
            penalty += dependency * 0.8  # 效果贡献归零的加权惩罚
            missing.append(card_name)
        elif count_in_D < 3:
            # 投入但不全→部分折扣
            shortfall = (3 - count_in_D) / 3
            penalty += dependency * shortfall * 0.3
    
    # 卡位机会成本（P50-ARCH-2的slot_opportunity_cost概念）
    slot_cost = sum(0.5 for _ in named_card_reqs)  # 每个指名卡占用0.5卡位成本
    
    return {
        'penalty': min(penalty, 5.0),
        'named_cards_missing': missing,
        'slot_cost': min(slot_cost, 3.0),
    }


# ===== P56-FIX-5: named_card_cost_dependency =====


def named_card_cost_dependency(card: Card, deck: List[Card]) -> Dict[str, float]:
    """P56-FIX-5: cost availability对指名卡依赖的联动折扣
    
    当cost的scope约束为EXACT_NAME类型时，cost的availability因子必须同时反映：
    (a) 该指名卡是否在D中（deckbuilding层）
    (b) 该指名卡是否在所需位置（gameplay层）
    (c) 该指名卡在该位置上的数量（若仅1张且已被消耗→cost不可用）
    
    公式：P(cost_available) = P(card_in_D) × P(card_in_location | card_in_D) × P(card_not_yet_consumed | card_in_D)
    
    返回: Dict[cost_type_or_name -> P(cost_available)]
    """
    from probability_tables import NAMED_CARD_LOCATION_PROB
    
    result: Dict[str, float] = {}
    
    for effect in card.ceffects[ROW_MAIN]:
        for cost in effect.costs:
            # 收集此cost涉及的所有指名卡
            named_cards: Set[str] = set()
            target_location: str = "DECK"  # 默认所需位置
            
            if cost.scope and cost.scope.scope_type == "EXACT_NAME":
                named_cards.add(cost.scope.value)
            for sc in cost.scope_constraints:
                if sc.scope_type == "EXACT_NAME":
                    named_cards.add(sc.value)
                if sc.scope_type == "LOCATION":
                    target_location = sc.value
            
            # 推断cost所需位置
            if cost.type in ("COST_BANISH_FROM_DECK_NAMED",):
                target_location = "DECK"
            elif cost.type in ("COST_BANISH", "COST_BANISH_SELF_FROM_GY"):
                target_location = "GY"
            elif cost.type in ("COST_BANISH_SELF", "COST_BANISH_SELF_FROM_FIELD"):
                target_location = "FIELD"
            elif cost.type == "COST_BANISH_FROM_HAND":
                target_location = "HAND"
            elif cost.type == "COST_DISCARD":
                target_location = "HAND"
            elif cost.type in ("COST_BANISH_SELF", "COST_TRIBUTE_SELF"):
                target_location = "FIELD"
            
            if not named_cards:
                # 非指名cost→使用通用availability（已在populate中设置）
                result[cost.type] = cost.deckbuilding_availability * cost.gameplay_availability
                continue
            
            # 对每个指名卡计算三级概率
            for card_name in named_cards:
                # (a) P(card_in_D): 该指名片是否在D中
                count_in_D = sum(1 for c in deck if c.cname == card_name)
                deck_counts = {0: 0.0, 1: 0.33, 2: 0.67, 3: 1.0}
                P_in_D = deck_counts.get(min(count_in_D, 3), 1.0)
                
                # (b) P(card_in_location | card_in_D): 该指名卡在该位置上的概率
                P_in_location = NAMED_CARD_LOCATION_PROB.get(target_location, 0.60)
                
                # (c) P(card_not_yet_consumed | card_in_D): 该卡尚未被消耗
                # 若仅1张且消耗型cost→不可用；2~3张→部分可用
                if cost.type in ("COST_BANISH", "COST_DESTROY_OWN", "COST_TRIBUTE",
                                 "COST_BANISH_FROM_DECK_NAMED", "COST_SEND_TO_GY"):
                    # 消耗型cost：复数copy增加可用概率
                    P_not_consumed = min(count_in_D / 3.0, 1.0) if count_in_D > 0 else 0.0
                else:
                    P_not_consumed = 0.80  # 非消耗型cost默认高可用
                
                # 合成：P(cost_available)
                P_cost_available = P_in_D * P_in_location * P_not_consumed
                key = f"{cost.type}:{card_name}"
                result[key] = min(P_cost_available, 1.0)
    
    return result


# ===== P56-FIX-1: deckbuilding_availability recompute from D =====
