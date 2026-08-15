from model.card import get_trigger_condition

"""_delay — 由 scoring/eff.py 拆出"""

import re
from typing import Optional


from model.card import Card, TriggerCondition, ROW_MAIN, iter_effect_groups_full
from utils import clamp, converge_factor_for_threshold
from probability_tables import STAT_EXPECT

def _calculate_delay_discount(card: Card) -> float:
    """计算延迟收益折现因子

    spec §7 lines 13093-13103:
      - AUTO_APPLY_FLAG_THEN_TRIGGER → 0.85
      - 遗言类触发（ON_SENT_TO_GY / ON_DESTROYED / ON_BANISHED / ON_LEAVE_FIELD / ON_TRIBUTED）→ 0.90
      - ON_END_PHASE + 需前置事件 → 0.85
    """
    delay_discount = 1.0
    for _, full, _ in iter_effect_groups_full(card, ROW_MAIN):
        tc = get_trigger_condition(full)
        if tc == TriggerCondition.AUTO_APPLY_FLAG_THEN_TRIGGER:
            delay_discount = min(delay_discount, 0.85)
        if tc in {
            TriggerCondition.ON_SENT_TO_GY,
            TriggerCondition.ON_DESTROYED,
            TriggerCondition.ON_BANISHED,
            TriggerCondition.ON_LEAVE_FIELD,
            TriggerCondition.ON_TRIBUTED,
        }:
            delay_discount = min(delay_discount, 0.90)
        if tc == TriggerCondition.ON_END_PHASE:
            # 若需前置事件（如送墓标记），保守取0.85
            delay_discount = min(delay_discount, 0.85)
    return delay_discount


# ============================================================
# P52-FIX-5: conditional_cost_penalty（成本可实现性折扣·加法模型）
# ============================================================
