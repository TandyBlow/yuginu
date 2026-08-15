from model.card import get_trigger_condition, get_trigger_decl

"""_synergy_bonuses — 由 icp.py 拆出(含 calculate_effect_icp 手术产物)"""


from model.card import (
    Card, TriggerCondition, ROW_MAIN,
    iter_effect_groups_full, meta_value,

)


def _self_enabling_chain_bonus(card: Card) -> float:
    """cost/effect为另一效果创造触发前提→自足性奖励"""
    bonus = 0.0
    row = list(iter_effect_groups_full(card, ROW_MAIN))
    for i, (_, full_i, atoms_i) in enumerate(row):
        for j, (_, full_j, atoms_j) in enumerate(row):
            if i == j: continue
            # cost将自身送去墓地→另一效果trigger=SELF_IN_GY
            for cost in meta_value(full_i, 'COSTS', []):
                if cost.type in ("COST_SEND_TO_GY", "COST_TRIBUTE_SELF", "COST_BANISH_SELF"):
                    if get_trigger_decl(full_j).trigger_constraint and get_trigger_decl(full_j).trigger_constraint.constraint_type == "SELF_IN_GY":
                        bonus += 0.3
                    if any(a.type == "SS_SELF_FROM_GY" for a in atoms_j):
                        bonus += 0.3
            # effect自身破坏→触发ON_DESTROYED
            for a in atoms_i:
                if a.type == "SELF_DESTRUCT_AS_CONSEQUENCE" or a.self_destruct_consequence:
                    tc = get_trigger_condition(full_j).name if get_trigger_condition(full_j) != TriggerCondition.UNKNOWN else ""
                    if tc in ("ON_DESTROYED", "ON_EFFECT_DESTROYED", "ON_SENT_TO_GY"):
                        bonus += 0.35
    return min(bonus, 1.5)


# ===== §3.4: cost_reuse_bonus（cost复用效率） =====


def _cost_reuse_bonus(card: Card) -> float:
    """同一笔cost服务多个效果→每额外服务+0.3"""
    bonus = 0.0
    cost_types = {}
    for _, full, _ in iter_effect_groups_full(card, ROW_MAIN):
        for cost in meta_value(full, 'COSTS', []):
            cost_types[cost.type] = cost_types.get(cost.type, 0) + 1
    for ct, count in cost_types.items():
        if count >= 2:
            bonus += 0.3 * (count - 1)  # 第二个起每个额外+0.3
    return min(bonus, 1.0)


# ===== P52-ARCH-4: cost_as_effect自动检测 =====

# cost事件→常见触发条件映射（用于ICP阶段的保守估算）
