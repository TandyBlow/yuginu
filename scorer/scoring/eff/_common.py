"""_common — 由 scoring/eff.py 拆出"""

from database.card_db import TYPE_SPELL, TYPE_TRAP
import re
from typing import Optional

from model.card import Card, TriggerCondition
from utils import clamp, converge_factor_for_threshold
from probability_tables import STAT_EXPECT

def count_cards_by_type(deck: list[Card], card_types: list[str]) -> int:
    """统计D中特定类型的卡数"""
    return sum(1 for c in deck if c.card_type in card_types)


def count_cards_by_continuous_st(deck: list[Card]) -> int:
    """统计D中永续魔法·陷阱卡数（近似）"""
    count = 0
    for c in deck:
        text = (c.effect_text or '') + (getattr(c, 'pendulum_effect', '') or '')
        if '永续' in text and (c.card_type & (TYPE_SPELL | TYPE_TRAP)):
            count += 1
    return count


# ============================================================
# 延迟收益折现（P13修复）
# ============================================================
