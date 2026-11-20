"""scoring.eff._delay — EFF 分子的延迟收益折现因子。

晚到的好处折现:触发链越长/越被动的效果,实际兑现率越低。
多处命中取最悲观(min);无命中为 1.0(不折)。
"""

from model.card import Card, TriggerCondition, ROW_MAIN
from model.card import get_trigger_condition, iter_effect_groups_full
from probability_tables import (
    DELAY_DISCOUNT_FLAG_THEN_TRIGGER, DELAY_DISCOUNT_LEGACY_TRIGGER, DELAY_DISCOUNT_END_PHASE,
)

_LEGACY_TRIGGERS = {
    TriggerCondition.ON_SENT_TO_GY,
    TriggerCondition.ON_DESTROYED,
    TriggerCondition.ON_BANISHED,
    TriggerCondition.ON_LEAVE_FIELD,
    TriggerCondition.ON_TRIBUTED,
}


def _calculate_delay_discount(card: Card) -> float:
    """延迟收益折现因子 ∈ {1.0, 0.90, 0.85}。

    - AUTO_APPLY_FLAG_THEN_TRIGGER(先贴标记后触发)→ 0.85
    - 遗言类触发(送墓/破坏/除外/离场/被解放)→ 0.90
    - ON_END_PHASE(结束阶段,常需前置事件铺垫)→ 0.85
    """
    delay_discount = 1.0
    for _, full, _ in iter_effect_groups_full(card, ROW_MAIN):
        tc = get_trigger_condition(full)
        if tc == TriggerCondition.AUTO_APPLY_FLAG_THEN_TRIGGER:
            delay_discount = min(delay_discount, DELAY_DISCOUNT_FLAG_THEN_TRIGGER)
        if tc in _LEGACY_TRIGGERS:
            delay_discount = min(delay_discount, DELAY_DISCOUNT_LEGACY_TRIGGER)
        if tc == TriggerCondition.ON_END_PHASE:
            delay_discount = min(delay_discount, DELAY_DISCOUNT_END_PHASE)
    return delay_discount
