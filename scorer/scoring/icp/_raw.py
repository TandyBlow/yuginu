"""_raw — 由 icp.py 拆出(含 calculate_effect_icp 手术产物)"""


from typing import List

from model.card import (
    Card,
)

from probability_tables import ICP_SCALE_FACTOR

from ._effect_icp_core import calculate_effect_icp


def icp_to_raw(icp) -> float:
    """ICP 未缩放 raw 值 = icp / ICP_SCALE_FACTOR。

    缩放已并入 calculate_icp(因子恒 1.0);保留此转换作唯一锚点——
    EFF 分子(score_card/iterative)与 ACC 低价值折扣(_isd_calc)共用,勿再内联同式。
    """
    if icp is None:
        return 0.0
    return icp / ICP_SCALE_FACTOR


def get_effect_icp_raw(full: List, atoms: List, card: Card) -> float:
    """获取效果原始ICP值（用于共享资源池竞争惩罚等场景）
    调用calculate_effect_icp并忽略deck参数（原始值无需卡组级修正）。
    """
    return calculate_effect_icp(full, atoms, card, deck=None)
