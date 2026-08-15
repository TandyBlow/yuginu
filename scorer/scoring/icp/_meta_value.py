"""_meta_value — 由 icp.py 拆出(含 calculate_effect_icp 手术产物)"""

from typing import List

from model.card import (
    Card, ScopeCondition, MetaEffectType, ROW_MAIN,
    iter_effect_groups, iter_effect_groups_full, meta_value, declaration_payload,
)


from ._scope_match import _scope_condition_matches_card
from ._meta_reachability import calculate_reachability, effect_can_be_useful_in_opponent_turn


def calculate_meta_effect_value(
    C: Card, D: List[Card],
    meta_type: MetaEffectType,
    affected_scope: List[ScopeCondition],
) -> float:
    """计算C的元效果对D中其他卡产生的总价值（§2.3.2.2精确公式）

    参数:
        C: 持有元效果的卡片
        D: 己方卡组
        meta_type: 元效果类型（如META_SPELL_SPEED_UPGRADE）
        affected_scope: 被影响卡的范围条件列表

    返回: 元效果的总ICP贡献
    """
    total_value = 0.0
    affected_cards: List[Card] = []

    # 1. 确定受影响卡集合
    for X in D:
        if X.cname == C.cname:
            continue  # X != C
        matches_all = True
        for sc in affected_scope:
            if not _scope_condition_matches_card(X, sc):
                matches_all = False
                break
        if matches_all:
            affected_cards.append(X)

    if not affected_cards:
        return 0.0

    # 2. 计算每张受影响卡的价值增量
    for X in affected_cards:
        reachability = calculate_reachability(C, X, affected_scope)

        if meta_type == MetaEffectType.META_SPELL_SPEED_UPGRADE:
            # spell_speed升级：X的每个SS1效果→临时变为SS2
            for m, full, atoms in iter_effect_groups_full(X, ROW_MAIN):
                if meta_value(full, 'SPELL_SPEED', 1) == 1 and effect_can_be_useful_in_opponent_turn(full):
                    icp_before = sum(a.base_value for a in atoms if not a.is_multiplier)
                    # SS1→SS2：speed_mult从1.0→1.3，增量=0.3×ICP_before
                    value_delta = icp_before * 0.3
                    total_value += value_delta * reachability

        elif meta_type == MetaEffectType.META_SPELL_SPEED_DOWNGRADE:
            # 降级：X的每个SS2效果→降到SS1
            for m, full, atoms in iter_effect_groups_full(X, ROW_MAIN):
                if meta_value(full, 'SPELL_SPEED', 1) >= 2:
                    icp_before = sum(a.base_value for a in atoms if not a.is_multiplier)
                    # SS2→SS1：speed_mult从1.3→1.0，降幅≈0.23
                    value_delta = icp_before * 0.23
                    total_value += value_delta * reachability

        elif meta_type == MetaEffectType.META_ACTIVATION_TIMING_EXPAND:
            # 时间窗口扩展：扩展X的可用时间窗口
            for m, full, atoms in iter_effect_groups_full(X, ROW_MAIN):
                if meta_value(full, 'SPELL_SPEED', 1) == 1:
                    icp_before = sum(a.base_value for a in atoms if not a.is_multiplier)
                    # 窗口扩展增量≈20%
                    value_delta = icp_before * 0.20
                    total_value += value_delta * reachability

        elif meta_type == MetaEffectType.META_PROTECTION_GRANT:
            # 保护赋予：X获得额外保护→VUL降低→ICP间接提升
            # §5.10 spec系数: vul_improvement × 0.5
            atk = X.catk or 1500
            level = X.clevel or 4
            vul_delta = min(3.5, 1.5 + atk / 2000.0 + level / 6.0)
            total_value += vul_delta * 0.5 * reachability

        elif meta_type == MetaEffectType.META_NEGATION_IMMUNITY_GRANT:
            # 效果无效化免疫
            for m, atoms in iter_effect_groups(X, ROW_MAIN):
                icp_total = sum(a.base_value for a in atoms if not a.is_multiplier)
                total_value += icp_total * 0.15 * reachability

        elif meta_type == MetaEffectType.META_ATK_DEF_AURA:
            # ATK/DEF光环
            # §5.10 spec系数: combat_gain × 0.3
            _ab = declaration_payload(C, 'META_ATK_AURA_VALUE')
            atk_bonus = _ab if _ab is not None else 500
            combat_gain = atk_bonus / 2000.0
            total_value += combat_gain * 0.3 * reachability

        elif meta_type == MetaEffectType.META_COUNTER_PROTECTION:
            # P57-FIX-3: 反制保护
            value_delta = 0.35 * 0.85 * 0.5
            total_value += value_delta * reachability

    # 3. 衰减因子：元效果依赖C在场上存活
    persistence_factor = _persistence_factor(C)
    total_value *= persistence_factor

    # 4. 归一化到大卡组
    total_value /= max(len(D), 1)

    return total_value


def _persistence_factor(C: Card) -> float:
    """元效果持有卡C在场上的存活因子（§2.3.2.2公式第3步）"""
    atk = C.catk or 1500
    if atk >= 3000:
        return 0.90
    elif atk >= 2500:
        return 0.85
    elif atk >= 2000:
        return 0.75
    elif atk >= 1500:
        return 0.65
    else:
        return 0.50
