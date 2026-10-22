"""_dda — D₂·DDA（需求驱动可达性）维度，P39-7 新增。

衡量 D 中其他卡对 C 的需求程度（作为素材、cost、效果目标等）。
与 ISD/Searchability/COND 并列的 ACC 第四维。
"""


from typing import List
from model.card import Card
from scoring.isd_extensions import demand_driven_accessibility_bonus


def _calculate_dda(card: Card, deck: List[Card]) -> float:
    """DDA（需求驱动可达性）——P39-7新增维度。
    衡量D中其他卡对C的需求程度（作为素材、cost、效果目标等）。
    返回0~10标尺值。

    spec: DDA = min(10, raw_demand / (deck_size/40) × 3)
    demand_driven_accessibility_bonus 返回原始需求累计值(≈0~6)，
    此处按框架公式归一化到0~10。
    """
    raw = demand_driven_accessibility_bonus(card, deck)
    deck_size = max(len(deck), 40)
    dda = raw / (deck_size / 40) * 3.0
    return min(dda, 10.0)
