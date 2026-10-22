"""_isd_nm — 非怪兽卡（魔法·陷阱）ISD 调度，规则表见 _isd_nm_rules"""


from typing import List
from database.card_db import TYPE_MONSTER, TYPE_TRAP, TYPE_PENDULUM
from model.card import Card
from utils import clamp
from ._isd_support import _detect_implicit_zone_condition
from probability_tables import ZONE_OCCUPANCY_PROBS
from ._isd_nm_rules import (spell_base, trap_effect_adjustment, trap_class_adjustment)


def _isd_non_monster(card: Card, deck: List[Card]) -> float:
    """非怪兽卡(陷阱·魔法)ISD (spec §4.1.3/§4.1.4)"""
    if card.ctype & TYPE_TRAP:
        # §4.1.4: 陷阱基础 7.0（需盖放一回合）+ 情境微调 + 卡类修正
        base = 7.0
        trap_adj, hand_activation = trap_effect_adjustment(card)
        trap_adj += trap_class_adjustment(card)
        if not hand_activation:  # 手卡发动路径 base 直接取 10，不参与调整与 clamp
            base = clamp(base + trap_adj, 3.0, 10.0)
        else:
            base = 10.0
    else:
        base = spell_base(card, deck)

    # §4.1.3: 隐式发动条件修正 ISD × (1 - 0.2 × (1 - P(区域有卡)))
    zone_info = _detect_implicit_zone_condition(card)
    if zone_info[0] is not None:
        zone_name, has_all = zone_info
        P = ZONE_OCCUPANCY_PROBS.get(zone_name, 0.5)
        isd_mult = 1.0 - 0.2 * (1.0 - P)  # = 0.8 + 0.2×P
        if has_all:
            isd_mult *= 0.85  # "全部"额外折扣
        base *= isd_mult
        # §4.1.3: 灵摆区操作 = 仅灵摆对局有价值（relevance_scope_discount）
        if zone_name == 'PENDULUM_ZONE':
            base = _pendulum_relevance_discount(card, deck, base)
    return clamp(base, 1, 10)


def _pendulum_relevance_discount(card: Card, deck: List[Card], base: float) -> float:
    pendulum_count = sum(1 for c in deck if c.ctype & TYPE_MONSTER and c.ctype & TYPE_PENDULUM)
    monster_count = sum(1 for c in deck if c.ctype & TYPE_MONSTER)
    pendulum_relevance = (pendulum_count / max(monster_count, 1)) * 0.6 + 0.0
    base *= min(1.0, 0.5 + pendulum_relevance)
    return max(base, 1.0)
