# -*- coding: utf-8 -*-
"""义务映射（§五.1 v3 拆分）：类/角色/身份→义务的守恒计算。

义务=去重并集：OBLIGATIONS[类] ∪ ROLE_OBLIGATION[角色] ∪ 身份规则
（unproven→O-IDENT+O-DEP；声明候选→O-DECL-ATTR）∪ needs_review 强制
O-UNCLASSIFIED-GAP。任何分支不得覆盖或丢弃已产生义务。
"""
OBLIGATIONS = {
    "wired_action": ["O-ACTION", "O-REPR-STRUCT"],
    "action_candidate": ["O-ACTION", "O-REPR-STRUCT"],
    "interaction_query": ["O-DEP", "O-REPR-STRUCT"],
    "interaction_select": ["O-DEP", "O-REPR-STRUCT"],
    "interaction_hint": ["O-REPR-STRUCT"],
    "chain_metadata": ["O-DEP", "O-REPR-STRUCT"],
    "flag_metadata": ["O-REPR-STRUCT", "O-DEP"],
    "declaration_surface": ["O-DECL-ATTR", "O-REPR-STRUCT"],
    "card_mutation": ["O-ACTION", "O-REPR-STRUCT"],
    "group_operation": ["O-DEP", "O-REPR-STRUCT"],
    "registration": ["O-REG", "O-REPR-STRUCT"],
    "helper_call": ["O-DEP", "O-IDENT", "O-REPR-STRUCT"],
    "name_call": ["O-DEP", "O-IDENT", "O-REPR-STRUCT"],
    "local_helper": ["O-DEP", "O-IDENT", "O-REPR-STRUCT"],
    "text_only": ["O-REPR-STRUCT"],
    "chained_call": ["O-DEP", "O-IDENT", "O-REPR-STRUCT"],
    "identity_unproven": ["O-IDENT", "O-DEP", "O-REPR-STRUCT"],
    "dynamic_call": ["O-DEP", "O-IDENT", "O-REPR-STRUCT"],
    "unresolved_receiver": ["O-IDENT", "O-DEP", "O-REPR-STRUCT"],
    "needs_review": ["O-REPR-STRUCT", "O-UNCLASSIFIED-GAP"],
    "noncall_structure": ["O-REPR-STRUCT"],
    "effect_record": ["O-REG"],
    "lua_to_v2_fidelity": ["O-FIDELITY"],
}

ROLE_OBLIGATION = {
    "effect_code_contextual": "O-TRIGGER",
    "handler_condition": "O-CONDITION",
    "handler_cost": "O-COST",
    "handler_target": "O-TARGET",
    "handler_operation": "O-OPERATION",
    "handler_value": "O-OPERATION",
    "effect_count_limit": "O-LIMIT",
    "effect_duration": "O-DURATION",
}
DECL_ROLES = ("effect_", "handler_")


def compute_obligations(primary_class, roles, identity_status, candidates):
    """守恒计算：类集合∪角色义务∪身份规则∪声明候选；去重保序。"""
    outs = list(OBLIGATIONS[primary_class])
    for role in roles:
        if role in ROLE_OBLIGATION:
            outs.append(ROLE_OBLIGATION[role])
        if primary_class == "declaration_surface" \
                or "declaration_surface" in (candidates or []) \
                or role.startswith(DECL_ROLES):
            outs.append("O-DECL-ATTR")
    if identity_status == "unproven":
        outs.extend(["O-IDENT", "O-DEP"])
    if primary_class == "needs_review":
        outs.append("O-UNCLASSIFIED-GAP")
    deduped = []
    for item in outs:
        if item not in deduped:
            deduped.append(item)
    return deduped
