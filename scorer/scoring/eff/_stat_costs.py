"""_stat_costs — 由 scoring/eff.py 拆出"""

import re
from typing import Optional

from model.card import Card, CardType, TrapType, TriggerCondition
from database.card_db import TYPE_NORMAL
from utils import clamp, converge_factor_for_threshold
from probability_tables import STAT_EXPECT

def calculate_stat_opportunity_cost(card: Card) -> float:
    """计算通常怪兽的stat机会成本——用低ATK怪兽占通召权的机会损失

    spec §7 P40-2
    """
    if not (card.type_val & TYPE_NORMAL):
        return 0.0
    level = card.level or 4
    expected_atk, expected_def = STAT_EXPECT.get(level, (1700, 1400))
    atk = card.atk or 0
    def_val = card.def_value or 0

    atk_gap = max(0, expected_atk - atk) / max(expected_atk, 1)
    def_gap = max(0, expected_def - def_val) / max(expected_def, 1)

    composite_gap = 0.7 * atk_gap + 0.3 * def_gap
    return min(0.8, composite_gap * 1.0)


# ============================================================
# P22: calculate_extra_deck_slot_cost（额外卡组卡位成本）
# ============================================================


def calculate_extra_deck_slot_cost(card: Card) -> float:
    """根据素材泛用性区分额外卡组卡位成本

    spec §7 P22
    """
    spec_val = 0.5
    if hasattr(card, 'material_requirement') and card.material_requirement is not None:
        spec_val = card.material_requirement.material_specificity
    if spec_val >= 0.80:
        return 0.30
    elif spec_val >= 0.60:
        return 0.40
    elif spec_val >= 0.40:
        return 0.50
    elif spec_val >= 0.20:
        return 0.60
    else:
        return 0.70


# ============================================================
# P37: tribute_cost_for_normal_summon（通常召唤祭品成本）
# ============================================================
