"""_named_dependency — 由 icp.py 拆出(含 calculate_effect_icp 手术产物)"""

from typing import Dict, List

from model.card import (
    Card, NamedCardDependencyProfile, ROW_MAIN,
)


from ._named_util import extract_exact_names, compute_base_ICP, infer_required_location
from ._effect_icp_core import calculate_effect_icp

def named_card_dependency_score(card: Card, deck: List[Card]) -> List[NamedCardDependencyProfile]:
    """评估C对EXACT_NAME指定卡的依赖程度及条件ICP衰减（§3.4.4 spec）

    扫描C的全部效果文本：
    1. 从cost_text和atom scopes_groups中提取所有EXACT_NAME引用
    2. 对每个指名卡名，计算：
       - dependent_value = 引用该卡名的效果的effect_ICP之和
       - severity = dependent_value / max(base_ICP, 0.1)
       - 条件价值 = standalone + dependent_value × P(available)

    返回：NamedCardDependencyProfile列表
    """
    from probability_tables import DEFAULT_LOCATION_PROBS

    # 1. 扫描所有指名卡引用（含cost_text和scope）
    all_named_refs = set()
    for effect in card.ceffects[ROW_MAIN]:
        if effect.cost_text:
            for name in extract_exact_names(effect.cost_text):
                all_named_refs.add(name)
        for atom in effect.atoms:
            for scopes in atom.scopes_groups:
                for scope in scopes:
                    if scope.scope_type == "EXACT_NAME":
                        all_named_refs.add(scope.value)

    if not all_named_refs:
        return []  # 无指名依赖→空列表

    # 计算完整ICP（不考虑指名卡依赖作为baseline）
    base_ICP = compute_base_ICP(card, deck)

    # 预计算每个effect的ICP用于dependent_value
    effect_icp_map: Dict[int, float] = {}
    for effect in card.ceffects[ROW_MAIN]:
        if effect.id >= 0:
            effect_icp_map[effect.id] = calculate_effect_icp(effect, card, deck)

    profiles = []

    for ref_name in all_named_refs:
        if ref_name == card.cname:
            continue  # 跳过自身引用

        # 计算依赖严重度 = 引用此卡名的effect_ICP之和 / base_ICP
        dependent_value = 0.0
        for effect in card.ceffects[ROW_MAIN]:
            all_text = (effect.effect_text or "") + (effect.cost_text or "")
            if ref_name in extract_exact_names(all_text):
                if effect.id >= 0 and effect.id in effect_icp_map:
                    dependent_value += effect_icp_map[effect.id]
                else:
                    dependent_value += calculate_effect_icp(effect, card, deck)
        severity = dependent_value / max(base_ICP, 0.1)
        severity = min(1.0, severity)  # 夹紧到[0,1]

        # D中的可得性
        count_in_D = sum(1 for c in deck if c.cname == ref_name)
        p_in_D = min(1.0, count_in_D / 3.0)

        # 所需位置的概率（从cost/effect的source_location推断）
        required_loc = infer_required_location(card, ref_name)
        p_location = DEFAULT_LOCATION_PROBS.get(required_loc, 0.5)

        # 计算条件价值
        standalone = base_ICP - dependent_value
        p_available = p_in_D * p_location
        conditional = standalone + dependent_value * p_available

        profiles.append(NamedCardDependencyProfile(
            dependent_card=card.cname,
            named_card=ref_name,
            dependency_severity=severity,
            p_in_D=p_in_D,
            p_in_location_given_in_D=p_location,
            standalone_ICP=standalone,
            conditional_ICP=conditional
        ))

    return profiles


# ===== P51-ARCH-3: 跨效果约束传播 =====
