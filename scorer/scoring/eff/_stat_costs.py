"""scoring.eff._stat_costs — EFF 分母的白板属性机会成本与额外卡组卡位成本。"""

from database.card_db import TYPE_NORMAL
from model.card import Card, material_requirement
from probability_tables import (
    STAT_EXPECT, STAT_EXPECT_FALLBACK,
    STAT_OPPORTUNITY_CAP, STAT_GAP_ATK_WEIGHT, STAT_GAP_DEF_WEIGHT,
    EXTRA_DECK_SLOT_TIERS, EXTRA_DECK_SLOT_FALLBACK,
)


def calculate_stat_opportunity_cost(card: Card) -> float:
    """通常怪兽的 stat 机会成本(P40-2)——低 ATK 白板占通召权的机会损失。

    与同等级 ATK/DEF 期望的加权差距,封顶 STAT_OPPORTUNITY_CAP。
    """
    if not (card.ctype & TYPE_NORMAL):
        return 0.0
    level = card.clevel or 4
    expected_atk, expected_def = STAT_EXPECT.get(level, STAT_EXPECT_FALLBACK)
    atk = card.catk or 0
    def_val = card.def_value or 0

    atk_gap = max(0, expected_atk - atk) / max(expected_atk, 1)
    def_gap = max(0, expected_def - def_val) / max(expected_def, 1)

    composite_gap = STAT_GAP_ATK_WEIGHT * atk_gap + STAT_GAP_DEF_WEIGHT * def_gap
    return min(STAT_OPPORTUNITY_CAP, composite_gap)


def calculate_extra_deck_slot_cost(card: Card) -> float:
    """额外卡组卡位成本(P22)——按素材专一度分档;越泛用挤占稀缺位越狠。"""
    spec_val = 0.5
    mr = material_requirement(card)
    if mr is not None:
        spec_val = mr.material_specificity
    for spec_floor, slot_cost in EXTRA_DECK_SLOT_TIERS:
        if spec_val >= spec_floor:
            return slot_cost
    return EXTRA_DECK_SLOT_FALLBACK
