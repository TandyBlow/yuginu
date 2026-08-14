"""_raw — 由 icp.py 拆出(含 calculate_effect_icp 手术产物)"""


from typing import List

from model.card import (
    Card, EffectMeta,
)


from ._effect_icp_core import calculate_effect_icp

def get_effect_icp_raw(meta: EffectMeta, atoms: List, card: Card) -> float:
    """获取效果原始ICP值（用于共享资源池竞争惩罚等场景）
    调用calculate_effect_icp并忽略deck参数（原始值无需卡组级修正）。
    """
    return calculate_effect_icp(meta, atoms, card, deck=None)
