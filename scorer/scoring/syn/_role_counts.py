from model.card import get_trigger_condition

"""_role_counts — 由 syn.py 拆出(含 3 巨函数手术产物)"""

from typing import Dict, List, Optional, Set, Tuple

from model.card import (
    Card, TriggerCondition, AtomEffect, ROW_MAIN,
    CostAtom, CostEvent, ScopeCondition, TriggerConstraint,
    TargetType, TimingWord, all_atoms, iter_effect_groups_full,

)
from database.card_db import TYPE_SYNCHRO


from ._roles_core import classify_roles_full

def _count_cards_with_role(deck: List[Card], role: str, exclude_name: str = "") -> int:
    """统计 D 中（不含排除卡）拥有指定角色的卡数"""
    count = 0
    for c in deck:
        if c.cname == exclude_name:
            continue
        c_roles = classify_roles_full(c, deck)
        if role in c_roles:
            count += 1
    return count


def count_cards_with_role(deck: List[Card], role: str, exclude_name: str = "") -> int:
    """统计 D 中（不含排除卡）拥有指定角色的卡数（公开别名）"""
    return _count_cards_with_role(deck, role, exclude_name)


def count_synchro_in_D(deck: List[Card]) -> int:
    """§5.5 R14: 统计 D 中同调怪兽的数量"""
    return sum(1 for c in deck if c.ctype & TYPE_SYNCHRO)


def count_cards_triggered_by_mill(deck: List[Card], mill_card: Card) -> int:
    """§5.5 R15: 统计 D 中可以被 mill_card 的堆墓（MILL）效果触发的卡的数量"""
    has_mill = any(
        a.type and a.type.startswith("MILL")
        for a in all_atoms(mill_card, ROW_MAIN)
    )
    if not has_mill:
        return 0
    count = 0
    for other in deck:
        if other.cname == mill_card.cname:
            continue
        for _, o_full, _ in iter_effect_groups_full(other, ROW_MAIN):
            if get_trigger_condition(o_full) in (
                TriggerCondition.ON_SENT_TO_GY,
                TriggerCondition.ON_DESTROYED,
                TriggerCondition.ON_DESTROYED_BY_OPPONENT,
                TriggerCondition.ON_SENT_TO_GY_BY_OPPONENT,
                TriggerCondition.ON_SENT_TO_GY_BY_OWN,
            ):
                count += 1
                break
    return count
