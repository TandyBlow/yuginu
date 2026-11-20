"""_ti_matching — 由 syn.py 拆出(含 3 巨函数手术产物)"""



from typing import Optional, Tuple



from ._constants import _ATOM_TO_TRIGGER_MAP, _TRIGGER_INHERENT_SPECIFICITY, _TRIGGER_SCOPE_SPECIFICITY_BONUS

def _get_listener_specificity_discount(trigger_condition_name: str, trigger_constraint=None) -> float:
    """§5.2 listener_specificity: 监听者泛用性折扣。

    泛用监听者(ON_SUMMON/ON_SPECIAL_SUMMON 无 scope 约束)触发面太宽→TI 虚高。
    特异性监听者(有 scope 约束或固有特异触发类型)折扣轻或无折扣。

    Args:
        trigger_condition_name: X 的触发条件枚举名
        trigger_constraint: X 的 TriggerConstraint(可选,含 TRIGGER_SOURCE_SCOPE)

    Returns:
        discount ∈ [0.35, 1.0]
    """
    inherent = _TRIGGER_INHERENT_SPECIFICITY.get(trigger_condition_name, 0.5)

    scope_bonus = 0.0
    if trigger_constraint and getattr(trigger_constraint, 'constraint_type', '') == 'TRIGGER_SOURCE_SCOPE':
        scope = getattr(trigger_constraint, 'scope', None)
        if scope:
            st = getattr(scope, 'scope_type', '')
            scope_bonus = _TRIGGER_SCOPE_SPECIFICITY_BONUS.get(st, 0.15)

    specificity = min(inherent + scope_bonus, 1.0)
    # maps [0,1] → [0.35, 1.0]: 最泛用×0.35, 最特异×1.0
    return 0.35 + specificity * 0.65


def atom_matches_trigger(atom_type: str, trigger_condition_name: str, atom_scopes=None, trigger_scopes=None, destroyed_card_type: str = "", atom_source_locations: Optional[set] = None) -> Tuple[bool, float]:
    """atom_matches_trigger 判定（spec §2.4.2）

    判定C的效果产出（由atom_type表示）是否匹配D中卡X的触发条件。

    Args:
        atom_type: 产出原子类型（如 "SS_FROM_DECK", "DESTROY"）
        trigger_condition_name: 触发条件枚举名（如 "ON_SPECIAL_SUMMON"）
        atom_scopes: 产出scope条件列表（可空，用于精确匹配）
        trigger_scopes: 触发条件scope列表（可空）
        destroyed_card_type: 被破坏的卡片类型（"MONSTER"/"SPELL"/"TRAP"/"ANY"/""），
            用于DESTROY原子的卡片类型匹配修正（spec P0修复）

    Returns:
        (is_match, discount):
            is_match: 是否匹配
            discount: 匹配精度折扣 ∈ [0.0, 1.0]
    """
    from probability_tables import TI_PRECISION_DISCOUNT

    matched_tcs = _ATOM_TO_TRIGGER_MAP.get(atom_type, [])
    if trigger_condition_name not in matched_tcs:
        return False, 0.0

    discount = 1.0

    # destroyed_card_type过滤（spec P0修复：区分"卡被破坏"vs"怪兽被破坏"vs"魔法被破坏"）
    # 若C破坏的是魔法/陷阱卡，而X的触发条件范围限定为"怪兽被破坏时"→不匹配
    if destroyed_card_type and destroyed_card_type != "ANY":
        if destroyed_card_type in ("SPELL", "TRAP") and trigger_scopes:
            # 检查trigger_scopes是否包含MONSTER-only约束
            scopes_text = str(trigger_scopes).upper()
            if "MONSTER" in scopes_text and "SPELL" not in scopes_text and "TRAP" not in scopes_text:
                # trigger范围限定为怪兽，但破坏的是魔法/陷阱→不匹配
                return False, 0.0
        if destroyed_card_type == "MONSTER" and trigger_scopes:
            scopes_text = str(trigger_scopes).upper()
            # 若trigger限定为魔法·陷阱被破坏→不匹配
            if ("SPELL" in scopes_text or "TRAP" in scopes_text) and "MONSTER" not in scopes_text:
                return False, 0.0

    # BANISH source_locations约束检查（spec P25增强·GAP-5）
    # 若C产出的除外事件有来源限定（如FROM_HAND/FROM_GY），
    # 而X触发条件限定为不同来源（如ON_BANISHED_FROM_GY vs HAND来源）→不匹配
    if atom_type == "BANISH" and trigger_condition_name != "ON_BANISHED":
        # 从触发条件名提取隐含来源
        source_from_trigger = ""
        if trigger_condition_name == "ON_BANISHED_FROM_HAND":
            source_from_trigger = "HAND"
        elif trigger_condition_name == "ON_BANISHED_FROM_GY":
            source_from_trigger = "GY"
        elif trigger_condition_name == "ON_BANISHED_FROM_FIELD":
            source_from_trigger = "FIELD"
        elif trigger_condition_name == "ON_BANISHED_FROM_DECK":
            source_from_trigger = "DECK"
        elif trigger_condition_name == "ON_BANISHED_FROM_HAND_GY":
            source_from_trigger = "HAND_GY"
        if source_from_trigger:
            if atom_source_locations:
                atom_loc_upper = {loc.upper() for loc in atom_source_locations}
                if source_from_trigger == "HAND_GY":
                    if not ("HAND" in atom_loc_upper or "GY" in atom_loc_upper):
                        return False, 0.0
                else:
                    if source_from_trigger not in atom_loc_upper:
                        return False, 0.0
            else:
                # 原子无来源信息→保守匹配，应用折扣
                from probability_tables import TI_PRECISION_DISCOUNT
                discount = min(discount, TI_PRECISION_DISCOUNT.get("BANISH_GENERIC_DISCOUNT", 0.7))

    # SS召唤方式子类型折扣（spec：C的产出是"同调召唤"而X的触发条件是ON_SPECIAL_SUMMON→×0.5）
    specific_summon_atoms = {"FUSION_SUMMON", "SYNCHRO_SUMMON", "XYZ_SUMMON", "LINK_SUMMON",
                             "SS_RITUAL_FROM_HAND", "SS_RITUAL_FROM_DECK"}
    if atom_type in specific_summon_atoms and trigger_condition_name == "ON_SPECIAL_SUMMON":
        discount = TI_PRECISION_DISCOUNT.get("SUMMON_TYPE_MISMATCH", 0.5)

    # 泛用除外vs来源限定除外折扣（spec：ON_BANISHED（无来源限定）→匹配但×0.7）
    if atom_type == "BANISH" and trigger_condition_name == "ON_BANISHED":
        discount = TI_PRECISION_DISCOUNT.get("BANISH_GENERIC_DISCOUNT", 0.7)

    # TRIGGER_CONSTRAINT过滤后折扣（spec：×0.85）
    if trigger_scopes:
        discount = min(discount, TI_PRECISION_DISCOUNT.get("TRIGGER_CONSTRAINT_FILTERED", 0.85))

    return True, discount


# ===== 价值/概率查询（2026-10-02 整理包拆至 _ti_value.py，此处再导出保持 9 个既有导入点不变） =====

from ._ti_value import get_effect_value, get_trigger_probability, get_effect_raw_value, scope_matches_card  # noqa: F401 再导出

