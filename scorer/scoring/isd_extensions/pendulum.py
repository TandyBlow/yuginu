"""isd_extensions.pendulum — 由 split_isd_extensions.py 从 isd_extensions.py 逐字切出。"""

from utils import clamp
from model.card import Card, TriggerCondition, AtomEffect, TargetOwner, ROW_MAIN, iter_effect_groups_full
from database.card_db import TYPE_PENDULUM
import re

from .eda_helpers import _eda_scope_matches

def calculate_pendulum_summon_availability(card: Card, deck: list[Card]) -> float:
    """
    灵摆召唤的可出性（spec §4.1.2）:
    灵摆召唤的可出性 = 0.7（基础）+ 0.3 × (D中有灵摆刻度能凑出目标等级的灵摆卡数 / D中灵摆卡总数)

    返回值 ∈ [0.0, 1.0]，仅在card是灵摆怪兽时有效（非灵摆怪兽返回0.0）。
    """
    if not (card.ctype & TYPE_PENDULUM):
        return 0.0

    total_pendulum = sum(
        1 for c in deck
        if c.ctype & TYPE_PENDULUM
    )
    if total_pendulum == 0:
        return 0.7  # 基础值，无其他灵摆卡也能放置自身

    target_level = card.clevel or 4
    qualifying_pendulum = 0
    for c in deck:
        if c.ctype & TYPE_PENDULUM:
            # 灵摆怪兽有左右两个刻度
            left_raw = getattr(c, 'pendulum_left', None)
            right_raw = getattr(c, 'pendulum_right', None)
            if left_raw is not None and right_raw is not None:
                left_val = left_raw if isinstance(left_raw, (int, float)) else left_raw
                right_val = right_raw if isinstance(right_raw, (int, float)) else right_raw
                # 灵摆刻度能凑出目标等级：左刻度 < target_level < 右刻度
                if left_val < target_level < right_val:
                    qualifying_pendulum += 1
            else:
                # 仅有单刻度值（如pendulum_scale），无法区分左右
                # 保守估计：每个灵摆卡有50%概率能凑出目标等级
                qualifying_pendulum += 0.5

    ratio = qualifying_pendulum / max(total_pendulum, 1)
    return 0.7 + 0.3 * ratio


# ===== §4.2: EDA — 额外卡组怪兽的独立检索/召唤可达性 =====


def _calculate_pendulum_eda(card: Card, deck: list[Card]) -> float:
    """
    §4.2 EDA (PENDULUM分支): 灵摆怪兽的灵摆刻度路径可达性

    衡量C作为灵摆刻度被成功放置/利用的容易程度，供 SEARCH_ACC 取 max。
    """
    eda = 1.5  # 基础：从手卡直接放置到灵摆区

    for other in deck:
        if other.cname == card.cname:
            continue
        for _, _, atoms in iter_effect_groups_full(other, ROW_MAIN):
            for atom in atoms:
                if atom.type is None:
                    continue
                # 从卡组直接放置到灵摆区
                if atom.type == 'PLACE_FROM_DECK' or atom.type == 'PLACE_FROM_DECK_GY':
                    target_locs = getattr(atom, 'target_location', '') or ''
                    source_locs = atom.source_locations or set()
                    if ('PENDULUM_ZONE' in target_locs or
                        any('PENDULUM' in str(s).upper() for s in source_locs)):
                        if _eda_scope_matches(atom, card):
                            eda += 3.0
                # 检索到手卡（可用于放置灵摆刻度）
                if atom.type.startswith('SEARCH'):
                    if _eda_scope_matches(atom, card):
                        eda += 2.0
                # 从额外卡组特召灵摆怪兽（灵摆召唤支持）
                if atom.type in ('SS_FROM_EXTRA_DECK',):
                    if 'PENDULUM_SUMMON' in str(atom.source_locations).upper() or \
                       atom.type == 'SS_FROM_EXTRA_DECK':
                        if _eda_scope_matches(atom, card):
                            eda += 2.5

    # 同等级区间灵摆卡便利度：其他灵摆卡能否与C凑出有效刻度
    target_level = card.clevel or 4
    for other in deck:
        if other.cname == card.cname:
            continue
        if other.ctype & TYPE_PENDULUM:
            left_raw = getattr(other, 'pendulum_left', None)
            right_raw = getattr(other, 'pendulum_right', None)
            if left_raw is not None and right_raw is not None:
                left_val = left_raw if isinstance(left_raw, (int, float)) else 0
                right_val = right_raw if isinstance(right_raw, (int, float)) else 13
                # 其他灵摆卡能凑出包含target_level的区间
                if left_val < target_level < right_val:
                    eda += 0.3
            elif other.ctype & TYPE_PENDULUM:
                ps = getattr(other, 'cplevel', 0)
                if isinstance(ps, (int, float)):
                    if ps < target_level:
                        eda += 0.15

    return eda
