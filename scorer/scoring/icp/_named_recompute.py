"""_named_recompute — 由 _named_scope.py 二次拆出"""

from typing import List, Set

from model.card import (
    Card, ROW_MAIN, ROW_PENDULUM,
)


def _count_deck_matching_scope(cost, deck) -> int:
    """数 D 中能满足 cost scope 条件的卡数（deck-supply count，非指名 scope 用）。"""
    scope_items = []
    if cost.scope is not None:
        scope_items.append(cost.scope)
    scope_items.extend(cost.scope_constraints)
    if not scope_items:
        return -1  # 无 scope → 不适用
    matches = 0
    for other in deck:
        for sc in scope_items:
            st = getattr(sc, 'scope_type', '')
            sv = getattr(sc, 'value', '')
            if st == 'ARCHETYPE' and sv in other.carchetypes:
                matches += 1
                break
            elif st == 'CARD_TYPE':
                if sv == 'MONSTER' and other.card_type_name == 'MONSTER':
                    matches += 1
                    break
                elif sv in ('CONTINUOUS_SPELL', 'CONTINUOUS_ST', 'SPELL') and other.card_type_name == 'SPELL':
                    matches += 1
                    break
                elif sv in ('CONTINUOUS_TRAP', 'TRAP') and other.card_type_name == 'TRAP':
                    matches += 1
                    break
            elif st == 'RACE' and sv in other.crace:
                matches += 1
                break
            elif st == 'ATTRIBUTE' and sv in other.cattr:
                matches += 1
                break
            elif st == 'LEVEL_EXACT' and sv == str(getattr(other, 'clevel', 0) or 0):
                matches += 1
                break
    return matches


def recompute_deckbuilding_availability_from_deck(card: Card, deck: List[Card]):
    """P56-FIX-1/P56-FIX-5: 当D数据可得时，重新计算CostAtom的deckbuilding_availability

    - EXACT_NAME（指名卡）cost：基于D中实际卡数 → {0.0, 0.33, 0.67, 1.0}
    - 带 scope 的非指名 cost（TRIBUTE/DESTROY/永续魔陷等）：数 D 中满足 scope 的卡数 → min(1, count/3)
    - 无 scope 的泛指 cost（丢弃1张手卡等）：保持 parse-time 默认（恒可得 1.0）
    """
    deck_counts_map = {0: 0.0, 1: 0.33, 2: 0.67, 3: 1.0}

    all_effects = card.ceffects[ROW_MAIN] + card.ceffects[ROW_PENDULUM]
    for effect in all_effects:
        for cost in effect.costs:
            # 收集指名卡
            named_cards: Set[str] = set()
            if cost.scope and cost.scope.scope_type == "EXACT_NAME":
                named_cards.add(cost.scope.value)
            for sc in cost.scope_constraints:
                if sc.scope_type == "EXACT_NAME":
                    named_cards.add(sc.value)

            if named_cards:
                # 取所有指名卡中count的最小值（最保守估计——"最缺的那个card"决定可得性）
                min_count = 3
                for card_name in named_cards:
                    count_in_D = sum(1 for c in deck if c.cname == card_name)
                    min_count = min(min_count, count_in_D)
                cost.deckbuilding_availability = deck_counts_map.get(min(min_count, 3), 0.0)
            elif cost.scope_constraints:
                # 非指名但带 scope → deck-derived 供给数（统一分支，替代旧 ACC 特化分支）
                count = _count_deck_matching_scope(cost, deck)
                if count >= 0:
                    cost.deckbuilding_availability = min(1.0, count / 3.0)
            # 无 scope 的泛指 cost 保持 parse-time 默认不变


# ===== P56-FIX-5 helper: 更新CostAtom的gameplay_availability =====


def recompute_gameplay_availability_for_named_costs(card: Card):
    """P56-FIX-5: 对于指名卡cost，精细计算gameplay_availability
    
    基于cost类型和所需位置推断gameplay层动态可得性。
    
    通用cost（如"丢弃1张手卡"≈0.90）远高于指名卡特定位置cost（如"除外墓地的「融合」"≈0.44）
    """
    from probability_tables import NAMED_CARD_LOCATION_PROB
    
    all_effects = card.ceffects[ROW_MAIN] + card.ceffects[ROW_PENDULUM]
    for effect in all_effects:
        for cost in effect.costs:
            # 检测是否有EXACT_NAME scope
            has_named = bool(cost.scope and cost.scope.scope_type == "EXACT_NAME")
            if not has_named:
                has_named = any(sc.scope_type == "EXACT_NAME" for sc in cost.scope_constraints)
            
            if has_named:
                # 推断所需位置
                target_location = "GY"  # 默认墓地（最常见的指名cost位置）
                if cost.type in ("COST_BANISH_FROM_DECK_NAMED",):
                    target_location = "DECK"
                elif cost.type in ("COST_BANISH_SELF", "COST_TRIBUTE_SELF", "COST_BANISH_SELF_FROM_FIELD"):
                    target_location = "FIELD"
                elif cost.type == "COST_DISCARD":
                    target_location = "HAND"
                elif cost.type == "COST_BANISH_FROM_HAND":
                    target_location = "HAND"
                
                # P(card_in_location | card_in_D) × P(card_not_yet_consumed)
                P_in_location = NAMED_CARD_LOCATION_PROB.get(target_location, 0.55)
                P_not_consumed = 0.80  # 默认80%未被消耗
                cost.gameplay_availability = min(P_in_location * P_not_consumed, 0.95)


# ===== 补充6: 自肃扣分独立函数 =====
