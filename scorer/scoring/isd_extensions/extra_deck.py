"""isd_extensions.extra_deck — 由 split_isd_extensions.py 从 isd_extensions.py 逐字切出。"""

from utils import clamp
from model.card import Card, CardType, MonsterType, Effect, TriggerCondition, AtomEffect, TargetOwner
import re

from .eda_helpers import _eda_scope_matches, _calculate_extra_deck_eda
from .pendulum import _calculate_pendulum_eda

def calculate_extra_deck_accessibility(card: Card, deck: list[Card]) -> float:
    """
    §4.2 EDA: 额外卡组怪兽的独立检索/召唤可达性（Extra Deck Accessibility）

    对于 card_type == MONSTER 且 monster_type ∈ {FUSION, SYNCHRO, XYZ, LINK} 的额外卡组怪兽，
    独立计算其从额外卡组的可达性路径。

    P38·G5/P39-2修复：PENDULUM 怪兽也可通过此函数计算其"灵摆刻度路径"的可达性，
    在 SEARCH_ACC 中取 max(主卡组检索结果, EDA) 以体现其双路径特性。
    见 spec "在 SEARCH_ACC 中整合 EDA" 异常：monster_type == PENDULUM 且可同时作为怪兽和灵摆刻度。

    返回值是原始EDA得分（非标准化），由调用方映射到适当范围。

    公式（额外卡组怪兽）:
    - 直接从额外卡组特殊召唤（无视正规手续）：+3.5
    - 从额外卡组加入手卡：+2.5
    - 字段检索（SEARCH_ARCHETYPE）：+1.5
    - 素材凑齐便利度（同等级/同种族/同属性）：+0.3 per matching card

    公式（PENDULUM 怪兽）:
    - 基础灵摆刻度放置可达性：+1.5（从手卡直接放置到灵摆区）
    - 从卡组直接放置到灵摆区：+3.0 per matching effect
    - 检索到手卡用于放置：+2.0 per matching effect
    - 同等级区间灵摆卡便利度：+0.3 per compatible scale
    """
    # 先处理额外卡组怪兽类型
    if card.card_type == CardType.MONSTER and card.monster_type in (
        MonsterType.FUSION, MonsterType.SYNCHRO, MonsterType.XYZ, MonsterType.LINK
    ):
        return _calculate_extra_deck_eda(card, deck)
    # PENDULUM 怪兽：灵摆刻度路径EDA
    if card.card_type == CardType.MONSTER and card.monster_type == MonsterType.PENDULUM:
        return _calculate_pendulum_eda(card, deck)
    return 0.0

    eda = 0.0
    is_xyz = card.monster_type == MonsterType.XYZ
    is_synchro = card.monster_type == MonsterType.SYNCHRO
    is_fusion = card.monster_type == MonsterType.FUSION
    is_link = card.monster_type == MonsterType.LINK

    for other in deck:
        if other.name == card.name:
            continue
        for eff in other.effects:
            for atom in eff.atoms:
                # --- 1. 直接从额外卡组特殊召唤（无视正规手续） ---
                # SS_SELF_FROM_EXTRA_DECK 或 SS_FROM_EXTRA_DECK
                if atom.type in ('SS_SELF_FROM_EXTRA_DECK', 'SS_FROM_EXTRA_DECK'):
                    if 'EXTRA_DECK' in atom.source_locations:
                        # 检查范围是否匹配C
                        if _eda_scope_matches(atom, card):
                            eda += 3.5

                # --- 2. 从额外卡组加入手卡 ---
                if atom.type and atom.type.startswith('SEARCH'):
                    if 'EXTRA_DECK' in atom.source_locations:
                        if _eda_scope_matches(atom, card):
                            eda += 2.5

                # --- 3. 字段检索（SEARCH_ARCHETYPE） ---
                if atom.type == 'SEARCH_ARCHETYPE':
                    if _eda_scope_matches(atom, card):
                        eda += 1.5

    # --- 4. 素材凑齐便利度 ---
    if is_xyz and card.rank is not None:
        # 同等级怪兽：每张可被通常召唤/特召上场的同等级怪兽 +0.3
        for other in deck:
            if other.name == card.name:
                continue
            if getattr(other, 'level', 0) == card.rank and other.card_type == CardType.MONSTER:
                # 检查是否能被通常召唤/特召（非额外卡组怪兽的默认条件）
                if other.monster_type not in (MonsterType.FUSION, MonsterType.SYNCHRO,
                                              MonsterType.XYZ, MonsterType.LINK):
                    eda += 0.3

    if is_synchro:
        # 调整怪兽（Tuner）：每张调整若能在D中找到另一张卡凑出C的等级，EDA += 0.3
        # 非调整素材：每张同等级/同种族可做素材的怪兽 +0.3
        mat = card.material_requirement
        if mat is not None:
            c_level = getattr(card, 'level', None) or 0
            for other in deck:
                if other.name == card.name:
                    continue
                if other.card_type != CardType.MONSTER:
                    continue
                # Tuner素材：检查该调整能否与D中某卡凑出C的等级
                if getattr(other, 'is_tuner', False) and other.monster_type not in (
                    MonsterType.FUSION, MonsterType.SYNCHRO, MonsterType.XYZ, MonsterType.LINK
                ):
                    tuner_level = getattr(other, 'level', None)
                    if tuner_level is not None and c_level > 0:
                        # 检查D中是否存在另一张卡，其等级 + tuner_level == c_level
                        need = c_level - tuner_level
                        if need > 0:
                            has_matching = any(
                                x.name != other.name and x.name != card.name
                                and x.card_type == CardType.MONSTER
                                and getattr(x, 'level', 0) == need
                                for x in deck
                            )
                            if has_matching:
                                eda += 0.3
                # 非调整素材：同种族
                if mat.race_restriction and other.race == mat.race_restriction:
                    if not getattr(other, 'is_tuner', False):
                        eda += 0.3
                # 等级匹配
                if mat.level_min is not None and mat.level_max is not None:
                    if other.level is not None and mat.level_min <= other.level <= mat.level_max:
                        if not getattr(other, 'is_tuner', False):
                            eda += 0.15

    return eda
