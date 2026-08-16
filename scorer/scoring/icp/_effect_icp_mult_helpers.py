"""_effect_icp_mult_helpers — 由 _effect_icp_mult.py 二次拆出(函数手术)。

_compute_effect_multipliers 单函数体超 200 行, 抽尾段独立逻辑:
  _compute_opponent_self_select(effect) — 返回 (self_select_discount, opponent_self_select)
零行为变更, 逐字搬运。
CONDITION_CLASS 原子已删除（2026-08-16 用户裁决：长度算分荒谬，整原子删除），
原 _apply_cond_timing_discount 随之移除——COND→timing 折扣不再生效。
"""
from ._factors import compute_self_select_discount


def _compute_opponent_self_select(full, atoms):
    """P44-GAP-3A/B/C: opponent_self_select_discount — 对方自选去除打折。

    P44-GAP-3C增强: 多区域OR选择时按对手偏好重新加权（§3.4.1.1）。
    返回 (self_select_discount, opponent_self_select)。
    Step A: 对方自选检测由 parser 算好进原子 target_selection 字段；Step A-5g(b):
    zones/is_mandatory 由 parser 算好进 IMPLICIT_ZONE_OPERATION 原子（禁读原文文本）。
    """
    opponent_self_select = any(
        a.target_selection == "OPPONENT_CHOOSES" for a in atoms
    )
    if opponent_self_select:
        oz = meta_value(full, 'IMPLICIT_ZONE_OPERATION', None)
        detected_zones = oz['zones'] if oz is not None else []
        is_mandatory = oz['is_mandatory'] if oz is not None else False
        self_select_discount = compute_self_select_discount(
            N_cards=1, zones=detected_zones, is_mandatory=is_mandatory
        )
    else:
        self_select_discount = 1.0
    return self_select_discount, opponent_self_select
