"""_named_recompute — 由 _named_scope.py 二次拆出"""

from typing import List, Set

from model.card import (
    Card, ROW_MAIN, ROW_PENDULUM,
    iter_effect_groups_full, meta_value,
)
from ._deck_cost_earn import is_deck_sourced_cost, _cost_deck_candidates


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

    for row in (ROW_MAIN, ROW_PENDULUM):
        for _, full, _ in iter_effect_groups_full(card, row):
            for cost in meta_value(full, 'COSTS', []):
                # 从卡组送墓/除外类cost：候选卡判定（无候选→availability 0→付不起死卡；
                # 有候选→按候选数分层，替代通用 OR 语义的 deck 供给计数）
                if is_deck_sourced_cost(cost):
                    cands = _cost_deck_candidates(cost, card, deck)
                    if not cands:
                        cost.deckbuilding_availability = 0.0
                    else:
                        cost.deckbuilding_availability = min(1.0, len(cands) / 3.0)
                    continue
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


# ===== 补充6: 自肃扣分独立函数 =====
