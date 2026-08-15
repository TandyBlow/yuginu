"""_lock_self — 由 acc.py 拆出"""


from typing import Dict, List, Optional, Set, Tuple
from model.card import Card, TriggerCondition, SummonOrigin, TriggerSubject, AmplificationConditionType, StapleCard, Lock, ROW_MAIN, iter_effect_groups_full
from utils import clamp
import re
from ._lock_staples import get_excluded_staples, get_exclusion_degree, calculate_archetype_purity

def calculate_self_lock_opportunity_cost(
    C: Optional[Card],
    D: List[Card],
    lock_type: str,
    lock_attribute: str = '',
) -> float:
    """P54-FIX-1（spec §4.3.0.1）: 自肃构筑机会成本计算。

    公式（spec §4.3.0.1）:
    lock_penalty = conflict_ratio × 2.0 + opportunity_cost_normalized

    其中:
    - conflict_ratio: D内与自肃冲突的卡占比
    - opportunity_cost: D外被排斥泛用卡的价值总和
    - opportunity_cost_normalized = opportunity_cost / 10.0（映射到0~1范围）

    参数：
        C: 包含自肃的卡（可为None，此时仅使用lock_type/lock_attribute）
        D: 卡组列表
        lock_type: 自肃类型（如LOCK_SS_ONLY_ATTRIBUTE）
        lock_attribute: 自肃的取值（如"暗"、"自奏圣乐"）

    返回：归一化的总机会成本值（0~1范围×purity_discount后）
    """
    # 1. D内冲突
    conflict_ratio = calculate_conflict_ratio(C, D, lock_type, lock_attribute)

    # 2. D外机会成本
    excluded_pool = get_excluded_staples(lock_type, lock_attribute)
    opportunity_cost = 0.0
    for staple in excluded_pool:
        exclusion_degree = get_exclusion_degree(staple, lock_type, lock_attribute)
        opportunity_cost += staple.play_rate * staple.icp * exclusion_degree

    # 3. archetype_purity_discount
    archetype_purity = calculate_archetype_purity(D)
    if archetype_purity >= 0.8:
        purity_discount = 0.3
    elif archetype_purity >= 0.5:
        purity_discount = 0.6
    else:
        purity_discount = 0.9

    opportunity_cost *= purity_discount

    # 4. 归一化（映射到0~1范围）
    opportunity_cost_normalized = opportunity_cost / 10.0

    # 注意：D内冲突惩罚（conflict_ratio）由§4.3现有自肃模型处理（在_calculate_conditions中已扣减-0.5/lock），
    # 此函数仅返回D外机会成本部分，避免重复扣减。
    # spec §4.3.0.1: return opportunity_cost_normalized
    return opportunity_cost_normalized


def calculate_conflict_ratio(C: Optional[Card], D: List[Card], lock_type: str, lock_attribute: str) -> float:
    """P54-FIX-1（spec §4.3.0.1）: 计算自肃与D中卡的冲突程度。

    对于LOCK_SS_ONLY_ATTRIBUTE(暗)类型的自肃：
    conflict_ratio = D中非lock_attribute属性的怪兽占比
    """
    if not D:
        return 0.0
    if lock_type == 'LOCK_SS_ONLY_ATTRIBUTE' and lock_attribute:
        non_matching = sum(
            1 for c in D
            if c.cattr and lock_attribute not in c.cattr
        )
        return non_matching / len(D)
    if lock_type == 'LOCK_SS_ONLY_ARCHETYPE' and lock_attribute:
        non_matching = sum(
            1 for c in D
            if not c.carchetypes or lock_attribute not in c.carchetypes
        )
        return non_matching / len(D)
    if lock_type in ('LOCK_SS_ONLY_RACE', 'LOCK_SS_ONLY_TYPE'):
        return 0.5
    return 0.0


def _calculate_lock_opportunity_cost(card: Card, deck: List[Card]) -> float:
    """P54-FIX-1（spec §4.3.0.1）: 自肃构筑机会成本（内部调用入口）。
    对card所有自肃分别计算机会成本后累加。
    """
    total_cost = 0.0
    for _, full, _ in iter_effect_groups_full(card, ROW_MAIN):
        for lock in [a.declaration_payload for a in full if a.type == 'SELF_LOCK']:
            if lock.scope == 'OPPONENT_ONLY':
                continue
            total_cost += calculate_self_lock_opportunity_cost(
                C=card, D=deck,
                lock_type=lock.lock_type,
                lock_attribute=lock.lock_value,
            )
    return clamp(total_cost, 0.0, 10.0)


# ====================================================================
# P50-ARCH-2: evaluate_deckbuilding_constraint（卡组建设约束综合评估）
# ====================================================================
