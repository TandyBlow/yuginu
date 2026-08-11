"""_cost_availability — 由 scoring/eff.py 拆出"""

from database.card_db import TYPE_MONSTER, TYPE_SPELL, TYPE_TRAP
import re
from typing import Optional

from model.card import Card, TriggerCondition, ROW_MAIN
from utils import clamp, converge_factor_for_threshold
from probability_tables import STAT_EXPECT

from ._common import count_cards_by_type, count_cards_by_continuous_st

from scoring.icp._cost import _base_cost_magnitude

def estimate_scope_field_availability(scope, deck: list[Card] | None) -> float:
    """从单个scope条件估算场上满足该条件的概率

    spec §3.2.2 P52-FIX-3/10 框架
    """
    if deck is None or len(deck) == 0:
        return 0.50
    # CARD_TYPE scope
    if scope.scope_type == "CARD_TYPE":
        target_types = {"CONTINUOUS_SPELL", "CONTINUOUS_TRAP", "CONTINUOUS_ST"}
        if scope.value in target_types:
            cont_count = count_cards_by_continuous_st(deck)
            # 密度->availability: 0→0.15, 3→0.50, 6→0.80, 10+→0.95
            avail = min(0.95, 0.15 + cont_count * 0.10)
            return avail
        if scope.value == "SPELL":
            spell_count = sum(1 for c in deck if c.ctype & TYPE_SPELL)
            return min(0.95, 0.20 + spell_count * 0.02)
        if scope.value == "TRAP":
            trap_count = sum(1 for c in deck if c.ctype & TYPE_TRAP)
            return min(0.95, 0.20 + trap_count * 0.02)
        if scope.value == "MONSTER":
            monster_count = sum(1 for c in deck if c.ctype & TYPE_MONSTER)
            return min(0.95, 0.30 + monster_count * 0.01)
        return 0.60
    # BATTLE_POSITION scope
    if scope.scope_type == "BATTLE_POSITION":
        # 表侧表示通常较易满足
        if scope.value == "FACEUP":
            return 0.80
        return 0.50
    # LOCATION scope (FIELD / GY / HAND / DECK)
    if scope.scope_type == "LOCATION":
        if scope.value == "FIELD":
            return 0.80
        if scope.value == "GY":
            return 0.70
        if scope.value == "HAND":
            return 0.90
        if scope.value == "DECK":
            return 0.60
        return 0.70
    # 默认保守估计
    return 0.50


def estimate_cost_availability(cost_atom, deck: list[Card] | None) -> float:
    """从scope_constraints估算成本目标的可得性

    spec §7 lines 13157-13183
    """
    if not cost_atom.scope_constraints or len(cost_atom.scope_constraints) == 0:
        # 无scope约束→总是可支付（如COST_DISCARD：只要手上有卡→availability=1.0）
        return 1.0

    availability = 1.0
    for sc in cost_atom.scope_constraints:
        sc_avail = estimate_scope_field_availability(sc, deck)
        availability *= sc_avail

    # 特殊类型上调
    if cost_atom.type == "COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY":
        if deck is not None:
            continuous_count = count_cards_by_continuous_st(deck)
        else:
            continuous_count = 0
        if continuous_count >= 7:
            availability = min(0.95, availability * 1.5)
        elif continuous_count >= 4:
            availability = min(0.90, availability * 1.3)

    return min(0.95, max(0.10, availability))


def calculate_conditional_cost_penalty(card: Card, deck: list[Card] | None) -> float:
    """计算cost动作的"条件可实现性惩罚"——加法模型（P52-FIX-5）

    spec §7 lines 13138-13155
    conditional_cost_penalty = Σ(cost_effective × (1 - availability_factor))
    """
    total_penalty = 0.0
    for eff in card.ceffects[ROW_MAIN]:
        for cost_atom in eff.costs:
            # §7 P52-FIX-5: cost_effective = 基础惩罚 × 数量（cost_atom.value 从不填充 → 原恒 0）
            base_cost = abs(_base_cost_magnitude(cost_atom))
            availability = cost_atom.availability_factor
            if availability is None:
                availability = estimate_cost_availability(cost_atom, deck)
            conditional_penalty = base_cost * (1.0 - availability)
            # synergy_rebate折扣
            synergy_rebate = cost_atom.synergy_rebate if cost_atom.synergy_rebate else 0.0
            conditional_penalty *= (1.0 - synergy_rebate * 0.5)
            total_penalty += conditional_penalty
    return total_penalty


# ============================================================
# P50-FIX-4: calculate_summon_rule_cost（SUMMON_RULE成本）
# ============================================================
