from model.card import get_trigger_condition, get_trigger_decl

"""_synergy_bonuses — 由 icp.py 拆出(含 calculate_effect_icp 手术产物)"""


from model.card import (
    Card, ROW_MAIN,

)


def _self_enabling_chain_bonus(card: Card) -> float:
    """cost/effect为另一效果创造触发前提→自足性奖励"""
    bonus = 0.0
    for i, ei in enumerate(card.ceffects[ROW_MAIN]):
        for j, ej in enumerate(card.ceffects[ROW_MAIN]):
            if i == j: continue
            # cost将自身送去墓地→另一效果trigger=SELF_IN_GY
            for cost in ei.costs:
                if cost.type in ("COST_SEND_TO_GY", "COST_TRIBUTE_SELF", "COST_BANISH_SELF"):
                    if get_trigger_decl(ej).trigger_constraint and get_trigger_decl(ej).trigger_constraint.constraint_type == "SELF_IN_GY":
                        bonus += 0.3
                    if any(a.type == "SS_SELF_FROM_GY" for a in ej.atoms):
                        bonus += 0.3
            # effect自身破坏→触发ON_DESTROYED
            for a in ei.atoms:
                if a.type == "SELF_DESTRUCT_AS_CONSEQUENCE" or a.self_destruct_consequence:
                    tc = get_trigger_condition(ej).name if get_trigger_condition(ej) else ""
                    if tc in ("ON_DESTROYED", "ON_EFFECT_DESTROYED", "ON_SENT_TO_GY"):
                        bonus += 0.35
    return min(bonus, 1.5)


# ===== §3.4: cost_reuse_bonus（cost复用效率） =====


def _cost_reuse_bonus(card: Card) -> float:
    """同一笔cost服务多个效果→每额外服务+0.3"""
    bonus = 0.0
    cost_types = {}
    for eff in card.ceffects[ROW_MAIN]:
        for cost in eff.costs:
            cost_types[cost.type] = cost_types.get(cost.type, 0) + 1
    for ct, count in cost_types.items():
        if count >= 2:
            bonus += 0.3 * (count - 1)  # 第二个起每个额外+0.3
    return min(bonus, 1.0)


# ===== P52-ARCH-4: cost_as_effect自动检测 =====

# cost事件→常见触发条件映射（用于ICP阶段的保守估算）
