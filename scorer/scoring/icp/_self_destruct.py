from model.card import get_trigger_condition

"""_self_destruct — 由 _restriction.py 二次拆出"""


from model.card import (
    Card, ROW_MAIN, ROW_PENDULUM,
    iter_effect_groups, iter_effect_groups_full, meta_value,

)
from database.card_db import TYPE_PENDULUM


def _post_success_self_destruct_cost(card: Card) -> float:
    """效果成功结算后作为制衡机制的自毁
    "那之后，这张卡破坏"——不是cost/状态条件自毁
    """
    total_penalty = 0.0
    for row in (ROW_MAIN, ROW_PENDULUM):
        for _, atoms in iter_effect_groups(card, row):
            for atom in atoms:
                if atom.self_destruct_consequence:
                    is_pendulum = bool(card.ctype & TYPE_PENDULUM)  # 原 OR 左侧 cplevel is not None 冗余，TYPE_PENDULUM 位已覆盖
                    if is_pendulum:
                        base = -1.5 * 0.55  # 灵摆：表侧进额外→可回收，net≈-0.83
                    else:
                        base = -2.5  # 非灵摆：永久损失场上存在+墓地资源位置
                    # 检查自身墓地触发效果（补偿）
                    has_gy_compensation = any(
                        get_trigger_condition(full).name in ("ON_DESTROYED", "ON_SENT_TO_GY", "ON_EFFECT_DESTROYED")
                        for _, full, _ in iter_effect_groups_full(card, ROW_MAIN)
                    )
                    if has_gy_compensation:
                        base *= 0.75  # designed_synergy_discount
                    total_penalty += base
    return total_penalty


# ===== P54-ARCH-1: 元效果子系统 =====


def _self_destruct_design_cost(card: Card) -> float:
    """自毁型卡片的净收益建模
    P50-FIX-5: conditional_negative_removability——可主动解除的负面弹性折扣
    """
    for _, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
        tc_name = get_trigger_condition(full).name if hasattr(get_trigger_condition(full), 'name') else ""
        if tc_name in ("ON_SUMMON", "ON_NORMAL_SUMMON"):
            has_self_destroy = any(
                a.type == "DESTROY" for a in atoms
            ) and meta_value(full, 'MANDATORY', False) and bool((meta_value(full, 'SELF_REFERENCE', None) or {}).get('in_effect'))
            if has_self_destroy:
                base_cost = 2.5
                # 检查墓地触发效果（补偿）
                for _, g_full, atoms2 in iter_effect_groups_full(card, ROW_MAIN):
                    if get_trigger_condition(g_full).name in ("ON_DESTROYED", "ON_SENT_TO_GY"):
                        discount = min(0.80, abs(sum(a.base_value for a in atoms2 if not a.is_multiplier)) / 5.0)
                        return base_cost * (1.0 - discount)
                return base_cost
    # P50-FIX-5: NEGATIVE_AURA + PASSIVE_CONDITIONAL_SELF_DESTROY → 可主动解除
    has_negative_aura = any(a.type == 'NEGATIVE_AURA' for _, atoms in iter_effect_groups(card, ROW_MAIN) for a in atoms)
    has_conditional_destruct = any(a.type == 'PASSIVE_CONDITIONAL_SELF_DESTROY' for _, atoms in iter_effect_groups(card, ROW_MAIN) for a in atoms)
    if has_negative_aura and has_conditional_destruct:
        return -1.0 * 0.25  # 战术弹性折扣：75%负面减免
    return 0.0


# ===== P28: USE_RESTRICTION 惩罚 =====
