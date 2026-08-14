"""_effect_icp_mult_helpers — 由 _effect_icp_mult.py 二次拆出(函数手术)。

_compute_effect_multipliers 单函数体超 200 行, 抽尾段两块独立逻辑:
  _apply_cond_timing_discount(effect)  — 就地变异 atom.timing_window_multiplier
  _compute_opponent_self_select(effect) — 返回 (self_select_discount, opponent_self_select)
零行为变更, 逐字搬运。
"""
from model.card import get_trigger_condition

import re


from model.card import Effect, TriggerCondition

from ._constants import opponent_self_select_patterns
from ._factors import compute_self_select_discount


def _apply_cond_timing_discount(effect: Effect):
    """P44-DIV-5: COND→timing_window 条件联动折扣。

    spec §4.3: cond_timing_discount = 0.50 + 0.50 × P_cond_met
    P_cond_met = max(0.1, 1.0 - abs(cond_penalty) / 5.0)
    适用范围: CONDITIONAL_IGNITION_FROM_*, IGNITION_FROM_HAND, ON_ACTIVATION_CONDITIONAL
    就地变异 effect.atoms[].timing_window_multiplier。
    """
    _cond_timing_triggers = frozenset({
        TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND,
        TriggerCondition.CONDITIONAL_IGNITION_FROM_GY,
        TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND_GY,
        TriggerCondition.CONDITIONAL_IGNITION_FROM_BANISH,
        TriggerCondition.CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE,
        TriggerCondition.IGNITION_FROM_HAND,
        TriggerCondition.ON_ACTIVATION_CONDITIONAL,
    })
    if get_trigger_condition(effect) not in _cond_timing_triggers:
        return
    # 估算cond_penalty（spec §4.3：COND扣分 = 条件文本扣分，不含trigger_condition基础扣分）
    # trigger_condition基础扣分(-1.5)已在acc.py的COND扣分表中处理，此处只取条件文本扣分
    cond_penalty_est = 0
    if effect.condition_text:
        ct = effect.condition_text
        # 自己场上没有怪兽存在的场合才能发动 → -1.0
        if re.search(r'自己场上没有怪兽存在的场合才能发动', ct):
            cond_penalty_est += -1.0
        # 对方场上有怪兽存在，自己场上没有怪兽存在的场合 → -1.5
        elif re.search(r'对方场上有怪兽存在[，,].{0,10}自己场上没有怪兽存在的场合', ct):
            cond_penalty_est += -1.5
        # 自己场上有「字段」仪式魔法卡存在的场合 → -2.0 + D密度×2.0
        elif re.search(r'自己场上有「[^」]+」怪兽存在的场合才能发动', ct):
            cond_penalty_est += -2.0
        # 自己墓地有「字段」仪式魔法卡存在的场合 → -2.4（spec line 9703）
        elif re.search(r'自己墓地有「[^」]+」', ct):
            cond_penalty_est += -2.4
        # 自己手卡是0张的场合才能发动 → -3.0
        elif re.search(r'自己手卡[是]?0张的场合才能发动', ct):
            cond_penalty_est += -3.0
        # 自己基本分是1000以下的场合才能发动 → -3.0
        elif re.search(r'自己基本分[是]?1000以下的场合才能发动', ct):
            cond_penalty_est += -3.0
        # 其他条件文本 → 按文本长度粗略估计（每40字约-0.5）
        else:
            len_penalty = min(0.0, -len(ct) / 80.0)
            cond_penalty_est += len_penalty
    P_cond_met = max(0.1, 1.0 - abs(cond_penalty_est) / 5.0)
    cond_timing_discount = 0.50 + 0.50 * P_cond_met
    for atom in effect.atoms:
        atom.timing_window_multiplier *= cond_timing_discount


def _compute_opponent_self_select(effect: Effect):
    """P44-GAP-3A/B/C: opponent_self_select_discount — 对方自选去除打折。

    P44-GAP-3C增强: 多区域OR选择时按对手偏好重新加权（§3.4.1.1）。
    返回 (self_select_discount, opponent_self_select)。
    """
    all_text = effect.condition_text + effect.effect_text
    opponent_self_select = any(
        bool(re.search(pattern, all_text))
        for pattern in opponent_self_select_patterns
    )
    if opponent_self_select:
        # P44-GAP-3C: 从文本中检测涉及的区域，按对手偏好加权
        zone_keywords = {
            '额外卡组': 'OPPONENT_EXTRA_DECK',
            '场上': 'OPPONENT_FIELD',
            '手卡': 'OPPONENT_HAND',
            '墓地': 'OPPONENT_GY',
        }
        detected_zones = [
            pref_key for kw, pref_key in zone_keywords.items()
            if kw in all_text
        ]
        is_mandatory = '必须' in all_text[:50]
        self_select_discount = compute_self_select_discount(
            N_cards=1, zones=detected_zones, is_mandatory=is_mandatory
        )
    else:
        self_select_discount = 1.0
    return self_select_discount, opponent_self_select
