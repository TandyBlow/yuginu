"""_core — 由 acc.py 拆出"""


from typing import List
from model.card import Card
from ._isd_calc import _calculate_isd
from ._search_main import _calculate_searchability
from ._cond_main import _calculate_conditions
from ._dda import _calculate_dda
from utils import clamp

def calculate_acc(card: Card, deck: List[Card], ctx=None) -> float:
    """计算D₂ ACC (0~10)
    spec §4.4 P39-7: ACC = 0.30×ISD + 0.30×SEARCH_ACC + 0.20×COND + 0.20×DDA
    """
    isd = _calculate_isd(card, deck, ctx)
    search_acc = _calculate_searchability(card, deck, ctx)
    cond = _calculate_conditions(card, deck)
    dda = _calculate_dda(card, deck)

    acc = 0.30 * isd + 0.30 * search_acc + 0.20 * cond + 0.20 * dda
    return round(clamp(acc, 0, 10), 1)
