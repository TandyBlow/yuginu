"""_lock_deck — 由 acc.py 拆出"""


from typing import Dict, List, Optional, Set, Tuple

from model.card import get_trigger_condition
from model.card import Card, TriggerCondition, SummonOrigin, TriggerSubject, AmplificationConditionType, StapleCard, Lock, declaration_names, ROW_MAIN, iter_effect_groups_full, meta_value
from utils import clamp
from ._isd_small_a import has_self_ss
from ._isd_small_b import tribute_ease
from ._search_chain import check_search_chain_feasibility
from ._isd_calc import _calculate_isd
from ._lock_self import calculate_self_lock_opportunity_cost, _calculate_lock_opportunity_cost
from ._lock_staples import calculate_archetype_purity

def evaluate_deckbuilding_constraint(card: Card, deck: List[Card]) -> tuple:
    """
    P50-ARCH-2: 评估C的所有卡组建设层面约束，返回(综合成本, 可行性评级)。

    综合成本用于EFF分母和ACC修正。
    可行性评级来自DeckbuildingFeasibility枚举。

    返回: (constraint_cost: float, deckbuilding_feasibility: str)
    """
    from model.card import DeckbuildingFeasibility

    constraint_cost = 0.0

    # 1. 提取召唤规则（INHERENT_SUMMON Type 2）中需要的指定卡名
    # 2026-08-13 迁移：Type 1 SUMMON_RULE 纯限制无 cost，迁为声明原子后不在 row1；
    # 指名卡依赖已由下方 declaration_names(NAME_REFERENCE) 覆盖。
    required_cards: Set[str] = set()
    for _, full, _ in iter_effect_groups_full(card, ROW_MAIN):
        if get_trigger_condition(full) != TriggerCondition.INHERENT_SUMMON:
            continue
        # 从「」中提取卡名（MENTIONS_CARD_NAME 原子 cost 列表，替代原文 cost_text 读）
        mentions = meta_value(full, 'MENTIONS_CARD_NAME', None)
        if mentions:
            for name in mentions.get('cost', []):
                if name != card.cname:
                    required_cards.add(name)
        # 从cost scope中提取EXACT_NAME
        for cost in meta_value(full, 'COSTS', []):
            if cost.scope and cost.scope.scope_type == 'EXACT_NAME':
                if cost.scope.value != card.cname:
                    required_cards.add(cost.scope.value)
            for sc in cost.scope_constraints:
                if sc.scope_type == 'EXACT_NAME' and sc.value != card.cname:
                    required_cards.add(sc.value)

    # 2. 从named_references中提取效果依赖的指名卡
    for ref_name in declaration_names(card, "NAME_REFERENCE"):
        if ref_name != card.cname:
            required_cards.add(ref_name)

    # 3. 对每个必须投入的卡名评估
    for card_name in required_cards:
        count_in_D = sum(1 for c in deck if c.cname == card_name)

        if count_in_D == 0:
            # 致命：D中无此卡→C完全不可用
            constraint_cost += 8.0
            continue

        # 卡位机会成本
        slot_cost = count_in_D * 0.5

        # 出场后永久损失风险：检查召唤规则成本中是否涉及"除外"该卡名
        # 2026-08-13 迁移：只查 INHERENT_SUMMON（Type 1 无 cost）。
        for _, full, _ in iter_effect_groups_full(card, ROW_MAIN):
            if get_trigger_condition(full) != TriggerCondition.INHERENT_SUMMON:
                continue
            # COSTS 原子：COST_BANISH_* 且 scope/scope_constraints 含 EXACT_NAME==card_name（原文 cost_text 读的语义化）
            _banishes_card = False
            for _cost in meta_value(full, 'COSTS', []):
                if not (_cost.type or '').startswith('COST_BANISH'):
                    continue
                _scopes = (list(_cost.scope_constraints)
                           + ([_cost.scope] if _cost.scope is not None else []))
                if any(getattr(_sc, 'scope_type', '') == 'EXACT_NAME' and getattr(_sc, 'value', '') == card_name for _sc in _scopes):
                    _banishes_card = True
                    break
            if not _banishes_card:
                continue
            if count_in_D == 1:
                slot_cost += 1.5
            elif count_in_D == 2:
                slot_cost += 0.5
            break

        constraint_cost += slot_cost

    # 4b. COST_REVEAL_WITH_ATTRIBUTE：效果发动依赖观看手卡中某属性怪兽（蛟龙②）
    # 卡组无该属性怪兽 → 效果无法发动（致命依赖）；有 → 依赖满足，象征性机会成本
    for _, full, _ in iter_effect_groups_full(card, ROW_MAIN):
        for cost in meta_value(full, 'COSTS', []):
            if cost.type != 'COST_REVEAL_WITH_ATTRIBUTE':
                continue
            _attr = None
            for _sc in cost.scope_constraints:
                if _sc.scope_type == 'ATTRIBUTE':
                    _attr = _sc.value
                    break
            if not _attr:
                continue  # 属性未知（"那属性"未解析）→ 保守跳过
            _attr_count = sum(1 for c in deck if _attr in c.cattr)
            if _attr_count == 0:
                constraint_cost += 6.0  # 无该属性 → 效果空转
            else:
                constraint_cost += 0.5

    # 5. 加上自肃机会成本
    constraint_cost += _calculate_lock_opportunity_cost(card, deck) * 0.5

    # 6. 评级转换
    if constraint_cost >= 8.0:
        feasibility = DeckbuildingFeasibility.IMPOSSIBLE
    elif constraint_cost >= 3.0:
        feasibility = DeckbuildingFeasibility.HEAVILY_CONSTRAINED
    elif constraint_cost >= 1.0:
        feasibility = DeckbuildingFeasibility.MODERATELY_CONSTRAINED
    else:
        feasibility = DeckbuildingFeasibility.UNCONSTRAINED

    return constraint_cost, feasibility


# ====================================================================
# P50-ARCH-2: 卡组建设约束对ACC的修正
# ====================================================================


def apply_deckbuilding_constraint_to_ACC(card: Card, deck: List[Card], acc_base: float) -> float:
    """
    将卡组建设约束修正应用于ACC。

    spec:
    - ISD_slot_penalty = constraint_cost × 0.3（最高扣2.4分）
    - 若deckbuilding_feasibility == IMPOSSIBLE → ACC = 0（完全不可用）
    - 在EFF分母中：raw_cost += constraint_cost × 0.5（在EFF模块中处理）
    """
    constraint_cost, feasibility = evaluate_deckbuilding_constraint(card, deck)

    if feasibility == DeckbuildingFeasibility.IMPOSSIBLE:
        return 0.0

    isd_penalty = min(constraint_cost * 0.3, 2.4)
    return max(acc_base - isd_penalty, 0.0)
