"""_synergy_asymmetry — 由 syn.py 拆出(含 3 巨函数手术产物)"""

from model.card import get_trigger_condition



from model.card import (
    TriggerCondition, ROW_MAIN,
    has_declaration, material_requirement, iter_effect_groups_full,

)
from database.card_db import TYPE_RITUAL, TYPE_TUNER, TYPE_SPIRIT, TYPE_GEMINI, TYPE_UNION


from ._causal_role import detect_causal_role, estimate_dependency_severity, estimate_supporter_scope, estimate_condition_satisfaction
from ._weights import (
    DEP_SEVERITY_LIGHT_DISCOUNT, DEP_SEVERITY_MID_DISCOUNT, DEP_SEVERITY_HEAVY_DISCOUNT,
    RISK_MITIGATION_CAP, RISK_MITIGATION_RATE,
    SUPPORTER_WIDE_PREMIUM, SUPPORTER_MID_PREMIUM, SUPPORTER_NARROW_PREMIUM,
    CONDITIONAL_TERMINAL_FLOOR,
)

def calculate_synergy_asymmetry(C, D):
    """
    P51-ARCH-5: 对C的trait_synergy应用不对称修正。
    C的角色通过causal_role_detection自动判定。
    返回修正乘数 ≥ 0，直接与trait_synergy相乘。
    """
    from model.card import CausalRole

    causal_role = detect_causal_role(C)

    # === 被动依赖型折扣 ===
    if causal_role == CausalRole.PASSIVE_DEPENDENT:
        dependency_severity = estimate_dependency_severity(C)
        if dependency_severity <= 1:
            dependency_discount = DEP_SEVERITY_LIGHT_DISCOUNT
        elif dependency_severity <= 2:
            dependency_discount = DEP_SEVERITY_MID_DISCOUNT
        else:
            dependency_discount = DEP_SEVERITY_HEAVY_DISCOUNT

        # 若D中字段密度高→依赖风险低→折扣减少
        field_density = 0.0
        if C.carchetypes and D:
            field_density = sum(1 for X in D if X.cname != C.cname and X.carchetypes & C.carchetypes) / len(D)
        risk_mitigation = min(RISK_MITIGATION_CAP, field_density * RISK_MITIGATION_RATE)
        dependency_discount += risk_mitigation
        dependency_discount = min(1.0, dependency_discount)

        return dependency_discount

    # === 主动贡献型溢价 ===
    elif causal_role == CausalRole.ACTIVE_SUPPORTER:
        supporter_scope = estimate_supporter_scope(C, D)
        if supporter_scope >= 6:
            return SUPPORTER_WIDE_PREMIUM
        elif supporter_scope >= 3:
            return SUPPORTER_MID_PREMIUM
        else:
            return SUPPORTER_NARROW_PREMIUM

    # === 条件性终端折扣 ===
    elif causal_role == CausalRole.CONDITIONAL_TERMINAL:
        p_condition_met = estimate_condition_satisfaction(C, D)
        return CONDITIONAL_TERMINAL_FLOOR + (1.0 - CONDITIONAL_TERMINAL_FLOOR) * p_condition_met

    # === 自足型 / 中性：无不对称修正 ===
    return 1.0


# ===== P52-ARCH-1: synergy_rebate填充 =====


def calc_ability_tag_contradiction_penalty(card, deck=None):
    """
    能力标签有效性检测（Ability Tag Contradiction Detection，P17修复）。
    当能力标签的正常使用前提与出场条件存在逻辑矛盾时，该能力标签的协同贡献应打折。
    返回 0~1 的惩罚乘数，1.0 = 无惩罚。
    """
    from model.card import TriggerCondition

    penalty = 1.0

    # 矛盾类型1：Tuner 但无法参与第一次同调
    if bool(card.ctype & TYPE_TUNER):
        cannot_ns = "不能通常召唤" in (card.cdesc or "")
        has_synchro_trigger = any(
            get_trigger_condition(full) == TriggerCondition.ON_SYNCHRO_SUMMON
            for _, full, _ in iter_effect_groups_full(card, ROW_MAIN)
        )
        if cannot_ns or has_synchro_trigger:
            penalty = min(penalty, 0.5)

    # 矛盾类型2：Spirit（回合结束回手）但自身出场依赖场上条件
    is_spirit_eff = bool(card.ctype & TYPE_SPIRIT)
    if is_spirit_eff:
        field_dependency = (
            has_declaration(card, "CANNOT_NORMAL_SUMMON")
            or card.summon_origin_requirement.name not in ("ANY", "NORMAL_SUMMONED")
        )
        if field_dependency:
            pf = 0.6
            # P41-12新增·矛盾类型2b：Spirit-like仪式怪兽的特殊矛盾
            if card.ctype & TYPE_RITUAL:
                pf = min(pf, 0.45)
                # 但若C有死后遗产（如token/墓地效果）来弥补短命损失→部分豁免
                has_post_departure = any(
                    atom.type == "SS_TOKEN"
                    or get_trigger_condition(full) in (
                        TriggerCondition.ON_DESTROYED,
                        TriggerCondition.ON_SENT_TO_GY,
                        TriggerCondition.ON_BANISHED,
                    )
                    for _, full, atoms in iter_effect_groups_full(card, ROW_MAIN)
                    for atom in atoms
                )
                if has_post_departure:
                    pf = 0.55  # 有死后遗产→惩罚部分缓解
            penalty = min(penalty, pf)

    # 矛盾类型3：二重怪兽但出场条件苛刻
    if bool(card.ctype & TYPE_GEMINI):
        if deck is not None:
            from scoring.acc import _calculate_isd
            if _calculate_isd(card, deck) < 4.0:
                penalty = min(penalty, 0.7)
        elif has_declaration(card, "CANNOT_NORMAL_SUMMON") or has_declaration(card, "CANNOT_SPECIAL_SUMMON"):
            penalty = min(penalty, 0.7)

    # 矛盾类型4：同盟怪兽但自身不能通常召唤
    if bool(card.ctype & TYPE_UNION):
        if "不能通常召唤" in (card.cdesc or ""):
            penalty = min(penalty, 0.6)

    return penalty


def count_cards_in_D_needing_combo(D, race, attribute, level, archetypes=None, card_name=None):
    """
    统计卡组D中需要指定（种族, 属性, 等级）组合作为素材的卡的数量。
    从material_requirement中检查各约束维度。
    符合 spec 签名：count_cards_in_D_needing_combo(D, C.race, C.attribute, C.level)
    """
    count = 0
    for X in D:
        mr = material_requirement(X)
        if mr is None:
            continue
        if mr.race_restriction and mr.race_restriction in race:
            count += 1
            continue
        if mr.attribute_restriction and mr.attribute_restriction in attribute:
            count += 1
            continue
        if mr.level_min is not None and level is not None and level >= mr.level_min:
            if mr.level_max is None or level <= mr.level_max:
                count += 1
                continue
        if mr.rank is not None and level is not None and level == mr.rank:
            count += 1
            continue
        if archetypes and mr.archetype_restriction and mr.archetype_restriction in archetypes:
            count += 1
            continue
        if card_name and mr.named_material and mr.named_material == card_name:
            count += 1
            continue
        if card_name and mr.named_materials and card_name in mr.named_materials:
            count += 1
            continue
    return count
