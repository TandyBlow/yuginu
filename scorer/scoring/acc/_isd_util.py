"""_isd_util — ISD 公开小工具（spec §补充16 API 面）"""


from typing import List
from model.card import Card, ROW_MAIN, iter_effect_groups
from ._isd_calc import _calculate_isd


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
