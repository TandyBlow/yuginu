"""_effect_icp_mult_helpers — 由 _effect_icp_mult.py 二次拆出(函数手术)。

_compute_effect_multipliers 单函数体超 200 行, 抽尾段两块独立逻辑:
  _apply_cond_timing_discount(effect)  — 就地变异 atom.timing_window_multiplier
  _compute_opponent_self_select(effect) — 返回 (self_select_discount, opponent_self_select)
零行为变更, 逐字搬运。
"""
from model.card import get_trigger_condition, meta_value


from model.card import TriggerCondition

from ._factors import compute_self_select_discount


def _apply_cond_timing_discount(full, atoms):
    """P44-DIV-5: COND→timing_window 条件联动折扣。

    spec §4.3: cond_timing_discount = 0.50 + 0.50 × P_cond_met
    P_cond_met = max(0.1, 1.0 - abs(cond_penalty) / 5.0)
    适用范围: CONDITIONAL_IGNITION_FROM_*, IGNITION_FROM_HAND, ON_ACTIVATION_CONDITIONAL
    就地变异 atoms[].timing_window_multiplier。
    Step A: 六档条件分类/惩罚由 parser 算好进 CONDITION_CLASS 原子（禁读原文文本）。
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
    if get_trigger_condition(full) not in _cond_timing_triggers:
        return
    # 估算cond_penalty（spec §4.3：COND扣分 = 条件文本扣分，不含trigger_condition基础扣分）
    # trigger_condition基础扣分(-1.5)已在acc.py的COND扣分表中处理，此处只取条件文本扣分
    cc = meta_value(full, 'CONDITION_CLASS', None)
    if cc is None:
        return  # 无条件文本（旧 gate: meta.condition_text 空）
    cond_penalty_est = cc['penalty'] if isinstance(cc, dict) else cc
    P_cond_met = max(0.1, 1.0 - abs(cond_penalty_est) / 5.0)
    cond_timing_discount = 0.50 + 0.50 * P_cond_met
    for atom in atoms:
        atom.timing_window_multiplier *= cond_timing_discount


def _compute_opponent_self_select(meta, atoms):
    """P44-GAP-3A/B/C: opponent_self_select_discount — 对方自选去除打折。

    P44-GAP-3C增强: 多区域OR选择时按对手偏好重新加权（§3.4.1.1）。
    返回 (self_select_discount, opponent_self_select)。
    Step A: 对方自选检测由 parser 算好进原子 target_selection 字段（禁读原文正则）；
    区域/强制细分（zones/is_mandatory）仍读原文（4b 迁）。
    """
    all_text = meta.condition_text + meta.effect_text
    opponent_self_select = any(
        a.target_selection == "OPPONENT_CHOOSES" for a in atoms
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
