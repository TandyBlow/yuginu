"""_causal_role — 由 syn.py 拆出(含 3 巨函数手术产物)"""

from typing import Dict, List, Optional, Set, Tuple

from model.card import effect_heads
from model.card import (
    Card, TriggerCondition, AtomEffect, ROW_MAIN,
    CostAtom, CostEvent, ScopeCondition, TriggerConstraint,
    TargetType, TimingWord, all_atoms, get_trigger_condition,
    iter_effect_groups_full, meta_value,

)


def detect_causal_role(C):
    """
    P51-ARCH-5: 从C的效果文本和跨效果约束自动判定C在字段体系中的功能角色。
    判定优先级：PASSIVE_DEPENDENT > ACTIVE_SUPPORTER > CONDITIONAL_TERMINAL > SELF_SUFFICIENT > NEUTRAL
    """
    from model.card import CausalRole

    # 检测1：被动依赖型——需要通过条件性自身限制/需要其他怪兽在场
    has_conditional_self_restriction = any(
        get_trigger_condition(m) == TriggerCondition.PASSIVE_CONDITIONAL_SELF_RESTRICTION
        for m in effect_heads(C, ROW_MAIN)
    )
    has_cross_effect_constraints = len(getattr(C, 'cross_effect_constraints', [])) > 0
    has_field_dependency_condition = any(
        "场上有" in (m.condition_text or "") and "张以上" in (m.condition_text or "")
        for m in effect_heads(C, ROW_MAIN) if m.condition_text
    )

    if has_conditional_self_restriction or has_field_dependency_condition:
        return CausalRole.PASSIVE_DEPENDENT

    # 检测2：主动贡献型——有支援其他字段卡的效果
    has_search_for_archetype = any(
        atom.type and atom.type.startswith("SEARCH") and
        any(scope.scope_type == "ARCHETYPE" for group in atom.scopes_groups for scope in group)
        for atom in all_atoms(C, ROW_MAIN)
    )
    has_ss_for_archetype = any(
        atom.type and atom.type.startswith("SS_") and
        any(scope.scope_type == "ARCHETYPE" for group in atom.scopes_groups for scope in group)
        for atom in all_atoms(C, ROW_MAIN)
    )
    has_protection_for_archetype = any(
        atom.type and ("IMMUNE" in atom.type or "UNAFFECTED" in atom.type or atom.type.startswith("DESTROY_SUBSTITUTE")) and
        any(scope.scope_type == "ARCHETYPE" for group in atom.scopes_groups for scope in group)
        for atom in all_atoms(C, ROW_MAIN)
    )

    if has_search_for_archetype or has_ss_for_archetype or has_protection_for_archetype:
        return CausalRole.ACTIVE_SUPPORTER

    # 检测3：条件性终端——有CONDITIONAL_NORMAL_SUMMON_MODIFICATION
    has_conditional_summon = any(
        get_trigger_condition(m) == TriggerCondition.CONDITIONAL_NORMAL_SUMMON_MODIFICATION
        for m in effect_heads(C, ROW_MAIN)
    )
    if has_conditional_summon:
        return CausalRole.CONDITIONAL_TERMINAL

    # 检测4：自足型——有self_enabling_chain_bonus
    # 若Card字段已缓存则直接读取，否则调用icp中的计算函数
    self_bonus = getattr(C, 'self_enabling_chain_bonus', 0.0)
    if self_bonus > 0:
        return CausalRole.SELF_SUFFICIENT
    try:
        from scoring.icp import _self_enabling_chain_bonus as _calc_self_bonus
        if _calc_self_bonus(C) > 0:
            C.self_enabling_chain_bonus = _calc_self_bonus(C)
            return CausalRole.SELF_SUFFICIENT
    except Exception:
        pass

    return CausalRole.NEUTRAL


def estimate_dependency_severity(C):
    """
    P51-ARCH-5: 估算C对字段队友的依赖程度。
    返回 1（轻微）到 3（重度）。
    """
    severity = 0.0

    # Step A-5: 不能攻击/不能发动 由 parser 发 SELF_ATTACK_BLOCKED/ACTIVATION_BLOCKED 原子
    for m, full, _ in iter_effect_groups_full(C, ROW_MAIN):
        if get_trigger_condition(m) == TriggerCondition.PASSIVE_CONDITIONAL_SELF_RESTRICTION:
            if meta_value(full, 'SELF_ATTACK_BLOCKED', False):
                severity += 1.5
            if meta_value(full, 'ACTIVATION_BLOCKED', False):
                severity += 2.0
        if get_trigger_condition(m) == TriggerCondition.CONDITIONAL_NORMAL_SUMMON_MODIFICATION:
            severity += 0.5

    # 检查跨效果约束
    for constraint in getattr(C, 'cross_effect_constraints', []):
        ct = constraint.constraint_type if hasattr(constraint, 'constraint_type') else str(constraint)
        if ct == "ATTACK_BLOCKED":
            severity += 1.0
        if ct == "ACTIVATION_BLOCKED":
            severity += 1.5

    return min(3.0, severity)


def estimate_supporter_scope(C, D):
    """
    P51-ARCH-5: 估算C支援了多少张同字段卡。
    通过C的SEARCH/SS/PROTECTION原子检查scope中ARCHETYPE类型的范围。
    """
    supported_archetypes = set()
    for atom in all_atoms(C, ROW_MAIN):
        if atom.type and (atom.type.startswith("SEARCH") or
                          atom.type.startswith("SS_") or
                          ("IMMUNE" in atom.type or "UNAFFECTED" in atom.type or atom.type.startswith("DESTROY_SUBSTITUTE"))):
            for group in (atom.scopes_groups or []):
                for scope in group:
                    if scope.scope_type == "ARCHETYPE" and scope.value:
                        supported_archetypes.add(scope.value)

    # 统计D中属于这些字段的卡数量（排除C自身）
    count = 0
    for X in D:
        if X.cname == C.cname:
            continue
        if X.carchetypes & supported_archetypes:
            count += 1
    return count


def estimate_condition_satisfaction(C, D):
    """
    P51-ARCH-5: 估算C的条件满足概率。
    基于字段密度和冲突环境的默认概率。
    """
    if not D:
        return 0.5
    # 统计C的字段在D中的密度
    if C.carchetypes:
        field_density = sum(1 for X in D if X.cname != C.cname and X.carchetypes & C.carchetypes) / max(len(D), 1)
    else:
        field_density = 0.0
    # 基础概率0.5 + 字段密度溢价（最大+0.5）
    return min(1.0, 0.5 + field_density * 0.8)
