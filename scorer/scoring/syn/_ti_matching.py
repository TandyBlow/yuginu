from model.card import get_trigger_condition, get_trigger_decl, meta_value

"""_ti_matching — 由 syn.py 拆出(含 3 巨函数手术产物)"""

from typing import Dict, List, Optional, Set, Tuple

from model.card import (
    Card, TriggerCondition, AtomEffect,
    CostAtom, CostEvent, ScopeCondition, TriggerConstraint,
    TargetType, TimingWord,

)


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


def get_effect_value(target_card: Card, atoms) -> float:
    """估算触发效果的ICP价值（spec TI_score公式中的trigger_value）

    取该效果所有原子的base_value绝对值之和作为触发后的价值。
    若效果无有效原子，返回默认值0.5。

    Args:
        target_card: 被触发卡X（用于上下文，暂未使用）
        atoms: 被触发效果的原子列表（去 Effect 包装后由调用方传入）

    Returns:
        trigger_value: 该触发效果的ICP价值估值
    """
    # 2026-08-11: 跳过 is_meta（TRIGGER 触发原子，base=0 不应按 0.5 计入）与 is_multiplier（freq 乘数原子）
    value = sum(abs(a.base_value) if a.base_value != 0.0 else 0.5
                for a in atoms if a.type and not a.is_meta and not a.is_multiplier)
    if value == 0.0:
        return 0.5
    return value


def get_trigger_probability(atom_type: str, full: Optional[list] = None) -> float:
    """获取触发概率（spec §2.4.2 触发概率表）

    基于C的产出性质和效果类型估算触发概率。

    Args:
        atom_type: 产出原子类型
        full: 效果组原子全列表（读 MANDATORY/SPELL_SPEED/OPPONENT_TURN_MENTION/TRIGGER_* 原子）

    Returns:
        触发概率 ∈ [0.0, 1.0]
    """
    from probability_tables import TI_TRIGGER_PROBABILITY

    if full is None:
        return TI_TRIGGER_PROBABILITY["OPTIONAL_CONDITIONAL"]

    # 必发效果
    if meta_value(full, 'MANDATORY', False):
        return TI_TRIGGER_PROBABILITY["MANDATORY"]

    # 主动发动且激活后必然产生该产出
    tc_name = get_trigger_condition(full).name if hasattr(get_trigger_condition(full), 'name') else ''
    ignition_types = {'IGNITION', 'IGNITION_FROM_HAND', 'IGNITION_FROM_PENDULUM_ZONE',
                      'CONDITIONAL_IGNITION_FROM_HAND', 'CONDITIONAL_IGNITION_FROM_GY',
                      'CONDITIONAL_IGNITION_FROM_HAND_GY', 'CONDITIONAL_IGNITION_FROM_BANISH'}
    if tc_name in ignition_types:
        return TI_TRIGGER_PROBABILITY["ACTIVE_CERTAIN"]

    # 需要在对手回合发动的效果（保留 spell_speed>=2 门控：SPELL_SPEED 原子仅 !=1 发射，缺省回退 1）
    if meta_value(full, 'SPELL_SPEED', 1) >= 2:
        if meta_value(full, 'OPPONENT_TURN_MENTION', None) is not None:
            return TI_TRIGGER_PROBABILITY["OPPONENT_TURN"]

    # 2026-08-16 阶段B: 触发三元组——响应对象玩家侧（替代旧 constraint 误判）
    _decl = get_trigger_decl(full)
    if _decl.player_side == 'OPPONENT':
        return TI_TRIGGER_PROBABILITY["OPPONENT_COOPERATION"]
    # 响应型触发 + 内容约束（灰流丽型：响应任意玩家的检索/特召/送墓类效果）→ 窗口收窄
    if _decl.content_filters:
        return TI_TRIGGER_PROBABILITY["RESPONSIVE_CONTENT"]

    # 需要对手配合（约束型，非三元组路径）
    if get_trigger_decl(full).trigger_constraint:
        ct = get_trigger_decl(full).trigger_constraint.constraint_type if hasattr(get_trigger_decl(full).trigger_constraint, 'constraint_type') else ''
        if ct and 'OPPONENT' in ct:
            return TI_TRIGGER_PROBABILITY["OPPONENT_COOPERATION"]

    # 选发但有明确条件
    return TI_TRIGGER_PROBABILITY["OPTIONAL_CONDITIONAL"]


def get_effect_raw_value(target_card: Card, atoms) -> float:
    """
    spec §补充7: 获取效果的原始ICP价值（get_effect_value的spec别名）

    委托给 get_effect_value，保持spec命名一致性。
    取该效果所有原子的base_value绝对值之和作为触发后的价值。
    """
    return get_effect_value(target_card, atoms)


def scope_matches_card(scope_cond: ScopeCondition, card: Card) -> bool:
    """
    spec §补充7: 检查卡card是否匹配单个scope条件。

    委托给 icp.match_single_scope，保持spec命名一致性。
    """
    from scoring.icp import match_single_scope
    return match_single_scope(scope_cond, card)


# ===== 补充7: cost_synergy_bonus 辅助函数 =====
