"""_core — 由 acc.py 拆出"""


from typing import List
from model.card import Card
from ._isd_calc import _calculate_isd
from ._search_main import _calculate_searchability
from ._cond_main import _calculate_conditions
from utils import clamp

def calculate_acc(card: Card, deck: List[Card]) -> float:
    """计算D₂ ACC (0~10)
    spec: ACC = 0.35×ISD + 0.35×SEARCH_ACC + 0.30×COND
    """
    isd = _calculate_isd(card, deck)
    search_acc = _calculate_searchability(card, deck)
    cond = _calculate_conditions(card, deck)
    
    acc = 0.35 * isd + 0.35 * search_acc + 0.30 * cond
    return round(clamp(acc, 0, 10), 1)
