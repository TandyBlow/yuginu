"""_role_quality — 由 syn.py 拆出(含 3 巨函数手术产物)"""

from model.card import get_trigger_condition, get_trigger_decl
from model.card import iter_effect_groups_full, meta_value


from database.card_db import TYPE_TRAP

from model.card import (
    Card, TriggerCondition, ROW_MAIN,
    all_atoms, iter_effect_groups_full, meta_value,

)


def _assess_searcher_quality(card: Card) -> float:
    """评估检索件的质量（精确度+自指溢价+范围广度）"""
    # §5.5 spec: SEARCH_ARCHETYPE=1.8, SEARCH_EXACT_NAME=1.5, SEARCH_BY_MONSTER_CARD_TYPE=1.55, SEARCH_ANY_MONSTER=1.5, SEARCH_RACE=1.3
    SEARCH_PRECISION_MAP = {
        "SEARCH_ARCHETYPE": 1.8,
        "SEARCH_EXACT_NAME": 1.5,
        "SEARCH_BY_MONSTER_CARD_TYPE": 1.55,
        "SEARCH_ANY_MONSTER": 1.5,
        "SEARCH_RACE": 1.3,
        "SEARCH_ATTRIBUTE": 1.3,
    }
    quality = 0.0
    atom_count = 0
    for a in all_atoms(card, ROW_MAIN):
        if a.type and a.type.startswith("SEARCH"):
            atom_count += 1
            precision_score = SEARCH_PRECISION_MAP.get(a.sub_type, 1.0)
            self_search_bonus = 0.3 if (a.sub_type == "SEARCH_EXACT_NAME" and a.is_self_search) else 0.0
            or_bonus = 0.2 if len(a.scopes_groups) > 1 else 0.0
            quality += precision_score + self_search_bonus + or_bonus
    return quality / max(1, atom_count)


def _assess_endboard_quality(card: Card) -> float:
    """评估终端的质量（阻抗覆盖面+原子价值总和）"""
    # counter_coverage 见 §5.5 R4 覆盖面评估
    coverage = 0.0
    all_atom_types = {a.type for a in all_atoms(card, ROW_MAIN) if a.type}
    has_ss2 = any(meta_value(full, 'SPELL_SPEED', 1) >= 2 for _, full, _ in iter_effect_groups_full(card, ROW_MAIN))
    is_trap = card.ctype & TYPE_TRAP
    can_activate_opponent_turn = has_ss2 or is_trap
    if can_activate_opponent_turn:
        has_negate_activation = any(t in ("NEGATE_ACTIVATION", "NEGATE_ACTIVATION_AND_DESTROY", "NEGATE_EFFECT_AND_DESTROY") for t in all_atom_types)
        has_negate_any = any(t and t.startswith("NEGATE") for t in all_atom_types)
        has_removal_ss2 = any(
            a.type in ("DESTROY", "BANISH", "BANISH_FACEDOWN", "SPIN", "BOUNCE", "SEND_TO_GY", "DESTROY_MASS", "BOUNCE_MASS")
            for m, full, atoms in iter_effect_groups_full(card, ROW_MAIN) if meta_value(full, 'SPELL_SPEED', 1) >= 2 or (is_trap and meta_value(full, 'SPELL_SPEED', 1) >= 1)
            for a in atoms if a.type
        )
        has_lock = any(t and t.startswith("LOCK") for t in all_atom_types)
        if has_negate_any or has_removal_ss2:
            coverage += 1.0
        if has_negate_activation or has_negate_any:
            coverage += 0.8
        if has_negate_activation or has_negate_any:
            coverage += 0.6
        has_summon_response = any(t == "NEGATE_SUMMON" for t in all_atom_types) or (
            has_removal_ss2 and any(
                get_trigger_condition(full) in (
                    TriggerCondition.ON_SUMMON, TriggerCondition.ON_NORMAL_SUMMON,
                    TriggerCondition.ON_SPECIAL_SUMMON, TriggerCondition.ON_SYNCHRO_SUMMON,
                    TriggerCondition.ON_FUSION_SUMMON, TriggerCondition.ON_XYZ_SUMMON,
                    TriggerCondition.ON_LINK_SUMMON, TriggerCondition.ON_PENDULUM_SUMMON,
                    TriggerCondition.ON_FLIP_SUMMON, TriggerCondition.ON_ANY,
                )
                for _, full, _ in iter_effect_groups_full(card, ROW_MAIN)
            )
        )
        if has_summon_response:
            coverage += 1.0
        has_attack_response = any(
            get_trigger_condition(full) == TriggerCondition.ON_ATTACK_DECLARED
            for _, full, _ in iter_effect_groups_full(card, ROW_MAIN)
        ) or any(t in ("NEGATE_ATTACK", "DESTROY_ATTACKING") for t in all_atom_types)
        if has_attack_response:
            coverage += 0.5
        if has_lock:
            coverage += 1.5
        coverage = min(coverage, 5.4)
    negation_value = sum(a.base_value for a in all_atoms(card, ROW_MAIN) if a.type and a.type.startswith("NEGATE"))
    removal_value = sum(a.base_value for a in all_atoms(card, ROW_MAIN) if a.type and a.type in ("DESTROY", "BANISH", "BANISH_FACEDOWN", "SPIN", "BOUNCE", "SEND_TO_GY", "DESTROY_MASS", "BOUNCE_MASS"))
    lock_value = sum(a.base_value for a in all_atoms(card, ROW_MAIN) if a.type and a.type.startswith("LOCK"))
    return (coverage / 5.4) * 3.0 + (negation_value + removal_value + lock_value) * 0.5


def _assess_breaker_quality(card: Card) -> float:
    """评估解场件的质量（去除原子价值+非取对象+scope广度）"""
    quality = 0.0
    for a in all_atoms(card, ROW_MAIN):
        if a.type in ("DESTROY", "BANISH", "BANISH_FACEDOWN", "SPIN", "BOUNCE", "SEND_TO_GY", "DESTROY_MASS", "BOUNCE_MASS"):
                quality += a.base_value
                if not a.is_targeting:
                    quality += 1.0  # 非取对象加成
                for sg in a.scopes_groups:
                    for s in sg:
                        if s.scope_type == "ANY" or s.value == "全部":
                            quality += 0.5  # 全场去除加成
                            break
                    else:
                        continue
                    break
    return quality


# ===== 角色质量评估函数（§5.5 P20修复） =====
# 当角色计数溢出时，仍保留最低质量保底，防止独特能力被完全忽略
# 每个角色的"溢出"分支不再返回 0，而是返回 quality_bonus（最低 0.15 × base_bonus）
# （2026-10-02 整理包：本注释原误挂在 _ns.py 末尾，按归属移入此文件）

def _assess_generic_role_quality(card: Card, role: str) -> float:
    """评估卡在指定角色上的通用质量（P20修复）"""
    if role == "Searcher":
        return _assess_searcher_quality(card)
    elif role == "EndBoard":
        return _assess_endboard_quality(card)
    elif role == "BoardBreaker":
        return _assess_breaker_quality(card)
    elif role == "Starter":
        # Starter质量：自跳原子价值总和
        return float(sum(a.base_value for a in all_atoms(card, ROW_MAIN) if a.type and a.type.startswith("SS_SELF")))
    elif role == "Extender":
        # Extender质量：SS类原子价值总和
        return float(sum(a.base_value for a in all_atoms(card, ROW_MAIN) if a.type and a.type.startswith("SS_")))
    elif role == "Handtrap":
        # Handtrap质量：手坑阻抗原子价值
        return float(sum(a.base_value for a in all_atoms(card, ROW_MAIN) if a.type and (a.type.startswith("NEGATE") or a.type in ("DESTROY", "BANISH", "BOUNCE", "SPIN", "SEND_TO_GY"))))
    elif role == "Recovery":
        # Recovery质量：RECOVER/SS_FROM_GY原子价值
        return float(sum(a.base_value for a in all_atoms(card, ROW_MAIN) if a.type and (a.type.startswith("RECOVER") or a.type == "SS_FROM_GY")))
    return 1.0


def _has_self_constraint_trigger(card: Card, target_tc: TriggerCondition) -> bool:
    """检查卡是否包含指定触发条件的自身约束版本（文本含"这张卡"）"""
    for _, full, _ in iter_effect_groups_full(card, ROW_MAIN):
        if get_trigger_condition(full) == target_tc:
            # 检查替代触发中的has_self_constraint
            if get_trigger_decl(full).alternative_trigger:
                for opt in get_trigger_decl(full).alternative_trigger.triggers:
                    if opt.has_self_constraint:
                        return True
            # 检查 SELF_REFERENCE 原子 in_cond_or_effect（cond/eff 各自含"这张卡"）
            _sr = meta_value(full, 'SELF_REFERENCE', None) or {}
            if _sr.get('in_cond_or_effect'):
                return True
    return False


# ===== §5.5 角色匹配得分（含P20修复：溢出分支加入质量保底） =====
