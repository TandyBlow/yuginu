from model.card import get_trigger_condition, get_trigger_decl

"""_cost_ti_bridge — 由 syn.py 拆出(含 3 巨函数手术产物)"""

from typing import Dict, List, Optional, Set, Tuple

from model.card import (
    Card, Effect, TriggerCondition, AtomEffect,
    CostAtom, CostEvent, ScopeCondition, TriggerConstraint,
    TargetType, TimingWord, DISCARD_SUBTYPE_COST_TYPES,

)


from ._ti_matching import scope_matches_card

def cost_matches_trigger(cost_atom: CostAtom, effect: Effect, card: Card) -> bool:
    """
    spec §补充7: 判断cost原子是否能触发指定效果。

    例：C的COST_TRIBUTE + X的ON_TRIBUTED且scope匹配card自身。
    """
    cost_to_trigger_map = {
        "COST_TRIBUTE":           "ON_TRIBUTED",
        "COST_SEND_TO_GY":        "ON_SENT_TO_GY",
        "COST_DESTROY_OWN":       "ON_DESTROYED",
        "COST_BANISH":            "ON_BANISHED",
        "COST_DISCARD":           "ON_DISCARD",
        "COST_DETACH_XYZ_MATERIAL": "ON_DETACHED_AS_XYZ_MATERIAL",
        "COST_RETURN_TO_HAND":    "ON_RETURNED_TO_HAND",
        "COST_RETURN_TO_DECK":    "ON_RETURNED_TO_DECK",
    }

    expected_trigger = cost_to_trigger_map.get(cost_atom.type)
    if expected_trigger is None and cost_atom.type in DISCARD_SUBTYPE_COST_TYPES:
        # P58: COST_DISCARD 限定子类型同样触发 ON_DISCARD（与 COST_DISCARD 同语义）
        expected_trigger = "ON_DISCARD"
    if expected_trigger is None:
        return False

    # 检查触发条件匹配
    tc_name = get_trigger_condition(effect).name if hasattr(get_trigger_condition(effect), 'name') else str(get_trigger_condition(effect))
    if tc_name != expected_trigger:
        # 如果是AlternativeTrigger，检查任一子选项
        if get_trigger_decl(effect).alternative_trigger:
            if not any(opt.trigger_condition == expected_trigger
                       for opt in get_trigger_decl(effect).alternative_trigger.triggers):
                return False
        else:
            return False

    # 检查scope匹配（cost操作的对象是否在effect的scope内）
    if effect.atoms:
        has_scope_constraint = False
        for atom in effect.atoms:
            if atom.scopes_groups:
                has_scope_constraint = True
                for scopes in atom.scopes_groups:
                    for scope in scopes:
                        if scope_matches_card(scope, card):
                            return True
        # 有atoms但没有任何scope约束 → 视为泛用触发 → 匹配
        if not has_scope_constraint:
            return True
        return False  # 有scope约束但不匹配
    return True  # 无scope约束 → 泛用触发 → 匹配


# ===== cost→TI桥接：工具函数 =====


def trigger_matches_cost_event(trigger_condition, cost_event_type, event_params):
    """检查X_effect的trigger_condition是否匹配cost_event_type及scope参数

    匹配规则：
    - cost_event_type（如SEND_TO_GY/TRIBUTE/BANISH）映射到trigger_condition
      （如ON_SENT_TO_GY/ON_TRIBUTED/ON_BANISHED）
    - 通过event_params中的target_scope进一步过滤

    Args:
        trigger_condition: X_effect的trigger_condition（TriggerCondition枚举或str）
        cost_event_type: cost动作产生的事件类型字符串（如"SEND_TO_GY"）
        event_params: dict，含target_scope, source_location, owner

    Returns:
        bool
    """
    tc_name = trigger_condition.name if hasattr(trigger_condition, 'name') else str(trigger_condition)
    if not tc_name:
        return False

    # cost事件类型→触发条件枚举名映射
    event_to_tc_map = {
        "TRIBUTE": ["ON_TRIBUTED"],
        "SEND_TO_GY": ["ON_SENT_TO_GY", "ON_SENT_TO_GY_BY_OWN"],
        "DISCARD": ["ON_DISCARD"],
        "BANISH": ["ON_BANISHED", "ON_BANISHED_FROM_FIELD", "ON_BANISHED_FROM_GY",
                     "ON_BANISHED_FROM_HAND", "ON_BANISHED_FROM_HAND_GY",
                     "ON_BANISHED_FROM_DECK"],
        "BANISH_FROM_FIELD": ["ON_BANISHED", "ON_BANISHED_FROM_FIELD"],
        "BANISH_FROM_GY": ["ON_BANISHED", "ON_BANISHED_FROM_GY"],
        "DESTROY": ["ON_DESTROYED", "ON_DESTROYED_BY_OWN"],
        "DETACH_XYZ_MATERIAL": ["ON_DETACHED_AS_XYZ_MATERIAL"],
        "RETURN_TO_HAND": ["ON_RETURNED_TO_HAND"],
        "RETURN_TO_DECK": ["ON_RETURNED_TO_DECK"],
    }
    expected_tcs = event_to_tc_map.get(cost_event_type, [])
    if tc_name not in expected_tcs:
        return False

    # 若event_params含target_scope，可在此做scope级高级过滤
    # （当前实现保持简单，保留扩展点供未来精确scope匹配）
    target_scope = event_params.get('target_scope', [])
    if target_scope:
        # scope过滤可在此强化 — P52-FIX-3/10扩展点
        pass

    return True


def violates_cost_event_constraint(trigger_constraint, cost_atom):
    """检查X_effect的trigger_constraint是否被cost_atom违反

    若X的触发效果有额外约束（如"对方把怪兽特殊召唤时"→需要对手操作），
    但cost_atom是C自身的支付操作（owner=OWN），则可能违反约束。

    Args:
        trigger_constraint: TriggerConstraint对象或None
        cost_atom: CostAtom对象

    Returns:
        bool — True表示违反（不应计入TI），False表示满足
    """
    if trigger_constraint is None:
        return False  # 无约束则默认不违反

    ct = trigger_constraint.constraint_type if hasattr(trigger_constraint, 'constraint_type') else ''

    # 约束要求对手操作，但cost是自己操作 → 违反
    if 'OPPONENT' in ct and 'OWN' in ct:
        # 若同时含双方则不过滤
        return False
    if 'OPPONENT' in ct:
        return True  # cost是己方操作，违反对手操作约束

    # scope级过滤：若约束的scope与cost_atom.scope互斥则违反
    constraint_scope = trigger_constraint.scope if hasattr(trigger_constraint, 'scope') else None
    if constraint_scope and cost_atom.scope:
        cs_type = constraint_scope.scope_type if hasattr(constraint_scope, 'scope_type') else ''
        cs_val = constraint_scope.value if hasattr(constraint_scope, 'value') else ''
        ca_type = cost_atom.scope.scope_type if hasattr(cost_atom.scope, 'scope_type') else ''
        ca_val = cost_atom.scope.value if hasattr(cost_atom.scope, 'value') else ''
        if cs_type == 'CONTROL' and cs_val == 'OPPONENT' and ca_type == 'CONTROL' and ca_val != 'OPPONENT':
            return True

    return False
