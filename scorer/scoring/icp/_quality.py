from model.card import get_trigger_condition

"""_quality_cost — 由 icp.py 拆出(含 calculate_effect_icp 手术产物)"""

from typing import Optional

from model.card import (
    Card, Effect, TriggerCondition, AtomEffect,

)
from probability_tables import (
    SOURCE_LOCATION, QUALITY, AND_COMPACT_PENALTY,
)


def _calculate_quality(atom: AtomEffect, card: Card, effect: Optional[Effect] = None) -> float:
    # P20修复·SEARCH原子不使用quality_multiplier（改用search_precision_multiplier）
    if atom.type and atom.type.startswith("SEARCH"):
        return 1.0
    if not atom.scopes_groups:
        return 1.0
    quality = 0.0  # OR语义：各ScopeGroup取最大值
    for scopes in atom.scopes_groups:
        scope_qualities = []
        for scope in scopes:
            st = scope.scope_type if hasattr(scope, 'scope_type') else "ANY"
            # P55-FIX-4/P56-ARCH-1: scope types with value-dependent quality (LINK_STATE, SUMMON_ORIGIN)
            # 在这些情况下，scope_type是分类，value区分具体状态→用组合键 "TYPE_VALUE" 查询
            lookup_key = st
            if hasattr(scope, 'value') and scope.value:
                composite_key = f"{st}_{scope.value}"
                if composite_key in QUALITY:
                    lookup_key = composite_key
            # spec §3.2.1: SS语境 EXACT_NAME quality = 0.85（PLACE/SEARCH语境保留0.90）
            if st == "EXACT_NAME" and atom.type and (
                atom.type.startswith("SS_") or
                atom.type in ("FUSION_SUMMON", "SYNCHRO_SUMMON", "XYZ_SUMMON", "LINK_SUMMON")
            ):
                scope_qualities.append(0.85)
                continue
            # §3.2.1 A MILL: 堆墓操作的ARCHETYPE_CARD/ARCHETYPE_MONSTER scope quality
            # 使用spec定义的1.0/0.9（而非QUALITY表中SEARCH导向的0.60/0.55）
            # 因为堆墓到墓地几乎总是可用资源，字段限定不降低价值
            if atom.type and atom.type.startswith("MILL"):
                if st == "ARCHETYPE_CARD":
                    scope_qualities.append(1.0)
                    continue
                elif st == "ARCHETYPE_MONSTER":
                    scope_qualities.append(0.9)
                    continue
            scope_qualities.append(QUALITY.get(lookup_key, 1.0))
        # §3.1 AND组: quality_of(group) = min(各scope类型乘数) × 0.85^(n-1)
        gq = min(scope_qualities) if scope_qualities else 1.0
        if len(scopes) >= 2:
            gq *= AND_COMPACT_PENALTY ** (len(scopes) - 1)
        quality = max(quality, gq)  # OR语义：取最优选择对应的质量乘数
    # P28-ISSUE-2: SPATIAL/ZONE 约束惩罚分化
    _spatial_zone_scope_types = frozenset({
        "SPATIAL", "ZONE",
        "LINKED_ZONE", "LINK_ARROW_POINTS_TO", "SAME_COLUMN", "ADJACENT_ZONE",
        "MAIN_MONSTER_ZONE", "EXTRA_MONSTER_ZONE", "PENDULUM_ZONE",
    })
    has_spatial_zone = any(
        s.scope_type in _spatial_zone_scope_types
        for group in atom.scopes_groups for s in group
    )
    if has_spatial_zone:
        # HAND来源修正×1.25：从手卡·墓地特召时SPATIAL只影响放置位置不影响能否找到目标
        if atom.source_locations and any(loc == "HAND" for loc in atom.source_locations):
            quality *= 1.25
        # IGNITION/QUICK修正×1.15：发动前提已被ISD惩罚过，SPATIAL不应重复叠加
        if effect is not None and effect.spell_speed >= 1:
            _departure_triggers = frozenset({
                TriggerCondition.ON_LEAVE_FIELD,
                TriggerCondition.ON_SENT_TO_GY,
                TriggerCondition.ON_SENT_TO_GY_BY_OPPONENT,
                TriggerCondition.ON_SENT_TO_GY_BY_OWN,
                TriggerCondition.ON_DESTROYED,
                TriggerCondition.ON_DESTROYED_BY_OPPONENT,
                TriggerCondition.ON_DESTROYED_BY_OPPONENT_EFFECT,
                TriggerCondition.ON_DESTROYED_BY_OPPONENT_BATTLE,
                TriggerCondition.ON_DESTROYED_BY_OWN,
                TriggerCondition.ON_BANISHED,
                TriggerCondition.ON_BANISHED_FROM_HAND,
                TriggerCondition.ON_BANISHED_FROM_GY,
                TriggerCondition.ON_BANISHED_FROM_HAND_GY,
                TriggerCondition.ON_BANISHED_FROM_FIELD,
                TriggerCondition.ON_BANISHED_FROM_DECK,
                TriggerCondition.ON_TRIBUTED,
            })
            if get_trigger_condition(effect) is None or get_trigger_condition(effect) not in _departure_triggers:
                quality *= 1.15
    # P47-FIX-4: 代破scope四层复合折扣（含所有代破子类型）
    if atom.type and (atom.type.startswith("DESTROY_SUBSTITUTE") or atom.type == "DESTROY_SUBSTITUTE") and atom.scopes_groups:
        # 代破保护范围越窄→价值越低，但保护精准度折扣比去除scope温和
        for scopes in atom.scopes_groups:
            for scope in scopes:
                st = scope.scope_type if hasattr(scope, 'scope_type') else ""
                if st == "RACE": quality *= 0.95  # 种族限定的代破仅5%折扣
                if st == "ATTRIBUTE": quality *= 0.95
                if st == "ARCHETYPE": quality *= 0.90  # 字段限定的代破10%折扣
                if scope.self_excluded: quality *= 0.92  # self_excluded
    return quality


def _calculate_source(atom: AtomEffect) -> float:
    """来源位置乘数 — P55-ARCH-3: AND/OR复合来源 + NEGATE source_location区分(P45-GAP-NEGLOC)

    OR复合（默认·source_locations_and=False）:
        source_location_multiplier = Σ( P(source_i) × value(source_i) )
        其中 P(source_i) 从 atom.source_probabilities 获取，若空则等权=1/n

    AND复合（source_locations_and=True·"各"语义）:
        source_location_multiplier = min(各来源位置的乘数) × 0.75
        反映'必须全部满足'的额外约束

    P60: 新增 source_probabilities 非等权支持和 source_multiplier_bonus 附加修正。
    """
    if atom.source_locations:
        multipliers = [SOURCE_LOCATION.get(loc, 1.0) for loc in atom.source_locations]
        if atom.source_locations_and:
            # AND复合：取最窄来源 × 复合惩罚
            result = min(multipliers) * 0.75
        else:
            # OR复合：概率加权和
            if atom.source_probabilities:
                # 非等权：使用atom级概率权重
                prob_sum = sum(atom.source_probabilities.get(loc, 0.0) for loc in atom.source_locations)
                if prob_sum > 0:
                    weighted = 0.0
                    for loc in atom.source_locations:
                        w = atom.source_probabilities.get(loc, 0.0) / prob_sum
                        weighted += w * SOURCE_LOCATION.get(loc, 1.0)
                    result = weighted
                else:
                    result = sum(multipliers) / len(multipliers)
            else:
                # 等权默认
                result = sum(multipliers) / len(multipliers)
        # P60: source_multiplier_bonus 附加修正（如SS_RITUAL_FROM_HAND_NO_SPELL×1.10）
        result *= atom.source_multiplier_bonus
        return result
    # P45-GAP-NEGLOC: NEGATE source_location区分
    if atom.type and atom.type.startswith("NEGATE"):
        # 从文本推断negate来源位置
        if hasattr(atom, 'negate_source') and atom.negate_source:
            return SOURCE_LOCATION.get(atom.negate_source, 1.0)
        # 默认：场上发动=1.0, 手卡=0.8, 墓地=1.5
        # 此处保守取1.0（场上默认）
        return 1.0
    return 1.0
