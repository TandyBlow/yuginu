"""_isd_small_a — 由 acc.py 拆出"""


from scoring.isd_extensions import demand_driven_accessibility_bonus, tribute_accessibility, tribute_accessibility_by_atk_def, summon_rule_cost_feasibility, summon_rule_cost_ease
from probability_tables import ZONE_OCCUPANCY_PROBS
from typing import Dict, List, Optional, Set, Tuple
from model.card import Card, TriggerCondition, SummonOrigin, TriggerSubject, AmplificationConditionType, StapleCard, Lock, ROW_MAIN, iter_effect_groups
from utils import clamp
import re

def _calculate_dda(card: Card, deck: List[Card]) -> float:
    """DDA（需求驱动可达性）——P39-7新增维度。
    衡量D中其他卡对C的需求程度（作为素材、cost、效果目标等）。
    返回0~10标尺值。

    spec: DDA = min(10, raw_demand / (deck_size/40) × 3)
    demand_driven_accessibility_bonus 返回原始需求累计值(≈0~6)，
    此处按框架公式归一化到0~10。
    """
    from scoring.isd_extensions import demand_driven_accessibility_bonus
    raw = demand_driven_accessibility_bonus(card, deck)
    deck_size = max(len(deck), 40)
    dda = raw / (deck_size / 40) * 3.0
    return min(dda, 10.0)


def calculate_isd(card: Card, deck: List[Card]) -> float:
    """
    计算一张卡的出场难度（Inherent Summoning Difficulty）。
    返回值 0~10。得分越高 = 越容易出场。
    (spec §补充 16 新增 public API)
    """
    return _calculate_isd(card, deck)


def has_self_ss(card: Card) -> bool:
    """
    检查卡是否有自身特殊召唤能力。
    返回值 True/False。
    (spec §补充 16 has_self_ss)
    """
    for m, atoms in iter_effect_groups(card, ROW_MAIN):
        for a in atoms:
            if a.type in (
                "SS_SELF_FROM_HAND",
                "SS_SELF_FROM_GY",
                "SS_SELF_FROM_BANISH",
                "SS_SELF_FROM_HAND_GY",
                "SS_SELF_FROM_PENDULUM_ZONE",
            ):
                return True
    return False


def _has_atom_with_scope(atoms, atom_type: str, scope_type_val: str) -> bool:
    """
    检查 atoms 是否有指定 atom_type 的原子，且其 scopes_groups 中包含
    scope_type == scope_type_val 的 ScopeCondition。
    (spec §补充 16 has_atom_with_scope)
    """
    for a in atoms:
        if a.type == atom_type:
            for sg in (a.scopes_groups or []):
                for s in sg:
                    if hasattr(s, 'scope_type') and s.scope_type == scope_type_val:
                        return True
                    if hasattr(s, 'value') and s.value == scope_type_val:
                        return True
    return False
