"""_trait_core — 由 syn.py 拆出(含 3 巨函数手术产物)"""

from typing import Dict, List, Optional, Set, Tuple

from model.card import (
    Card, Effect, TriggerCondition, AtomEffect, ROW_MAIN,
    CostAtom, CostEvent, ScopeCondition, TriggerConstraint,
    TargetType, TimingWord,
    declaration_first_name,
)
from database.card_db import TYPE_SYNCHRO, TYPE_XYZ, TYPE_TUNER, TYPE_SPIRIT

from ._trait_bonus import _trait_archetype_synergy_bonus, _trait_apply_scarcity_bonus, _trait_apply_ability_tag_penalty
from ._trait_penalty import _trait_apply_field_cycle_penalty, _trait_apply_lone_attacker_discount
from ._trait_reference import _trait_named_reference_synergy

def _calc_trait_synergy(card, deck, card_db=None):
    """§5.6 trait_synergy 计算（精确对应 spec 第 11201-11301 行）

    trait_synergy = Σ_overlap / max(len(D)-1, 1) + archetype_synergy_bonus / max(len(D)-1, 1) + trait_scarcity_bonus
    
    每个 X ∈ D (X ≠ C)：
      - 字段匹配：每共享一个字段 +1.0
      - 卡名级别协同（treated_as_name）：如卡名被当作特定卡名使用，检查X的效果文本或名称
      - 基本属性匹配：种族/属性/等级/阶级
      - 调整兼容性
      - 等级变更协同（LEVEL_CHANGE_SELF / LEVEL_CHANGE_OTHER）
    """
    (trait_synergy, D_size, tuner_overlap, archetype_overlap_total, spirit_penalty) = _trait_overlap_core(card, deck, card_db)
    archetype_synergy_bonus = _trait_archetype_synergy_bonus(card, deck, D_size)
    trait_synergy += archetype_synergy_bonus
    trait_synergy = _trait_apply_scarcity_bonus(card, deck, card_db, trait_synergy, D_size)
    trait_synergy = _trait_apply_ability_tag_penalty(card, deck, trait_synergy, tuner_overlap, D_size)
    trait_synergy = _trait_apply_field_cycle_penalty(card, deck, trait_synergy, archetype_overlap_total, archetype_synergy_bonus, D_size)
    trait_synergy = _trait_apply_lone_attacker_discount(card, trait_synergy, archetype_overlap_total, D_size)
    trait_synergy += spirit_penalty
    trait_synergy = _trait_named_reference_synergy(card, deck, trait_synergy, D_size)
    return max(trait_synergy, 0.0)


def _extract_delta_level(card_obj):
    """从LEVEL_CHANGE_SELF原子中提取等级变化量（上升为正，下降为负）"""
    for eff in card_obj.ceffects[ROW_MAIN]:
        for atom in eff.atoms:
            if atom.type == "LEVEL_CHANGE_SELF":
                if hasattr(atom, 'quantity') and atom.quantity:
                    return int(atom.quantity)
                if hasattr(atom, 'base_value') and atom.base_value:
                    return int(atom.base_value)
    return 0


def _trait_overlap_core(card, deck, card_db):
    D_size = len(deck)
    if D_size <= 1:
        return 0.0

    # === P41-12: Spirit矛盾检测 ===
    is_spirit_eff = bool(card.ctype & TYPE_SPIRIT)
    spirit_penalty = -0.35 if is_spirit_eff else 0.0

    # 收集C的所有原子类型（用于LEVEL_CHANGE路径）
    all_atom_types = set()
    for eff in card.ceffects[ROW_MAIN]:
        for atom in eff.atoms:
            if atom.type:
                all_atom_types.add(atom.type)
    
    has_level_change_self = "LEVEL_CHANGE_SELF" in all_atom_types
    has_level_change_other = "LEVEL_CHANGE_OTHER" in all_atom_types


    delta_level = _extract_delta_level(card) if has_level_change_self else 0

    # 收集D中的调整怪兽和非调整怪兽（用于LEVEL_CHANGE_SELF路径）
    d_tuners = [X for X in deck if X.cname != card.cname and bool(X.ctype & TYPE_TUNER) and X.clevel is not None]
    d_synchros = [X for X in deck if X.cname != card.cname
                  and X.ctype & TYPE_SYNCHRO
                  and X.clevel is not None]

    # ==================== 主循环 ====================
    total_overlap = 0.0
    tuner_overlap = 0.0      # P17: 记录能力标签相关overlap
    archetype_overlap_total = 0.0  # P17-fix: 记录字段匹配overlap（用于循环依赖惩罚）

    # ---- 等级变更协同（不依赖 X，在 X 循环外计算一次） ----
    # 2. LEVEL_CHANGE_SELF：C 自身等级变更后能否与 D 中调整怪兽凑出 D 中同调怪兽的目标等级
    if has_level_change_self and delta_level != 0:
        c_lv = card.clevel
        if c_lv is not None:
            for synchro_card in d_synchros:
                target_level = synchro_card.clevel
                if target_level is None:
                    continue
                for tuner_card in d_tuners:
                    t_lv = tuner_card.clevel
                    if t_lv is None:
                        continue
                    base_sum = c_lv + t_lv  # 自然等级和
                    adjusted_sum = (c_lv + delta_level) + t_lv  # 变更后等级和
                    # 若自然等级无法凑出目标，但变更后等级可以→关键等级对齐协同
                    if base_sum != target_level and adjusted_sum == target_level:
                        total_overlap += 0.6
                    # 若自然等级可以凑出目标，变更后也可以→冗余但保留等级灵活性
                    elif base_sum == target_level and adjusted_sum == target_level:
                        total_overlap += 0.2

    # 3. LEVEL_CHANGE_OTHER：C 能变更其他怪兽等级→D 中调整/同调/超量怪兽受益
    if has_level_change_other:
        for X2 in deck:
            if X2.cname == card.cname:
                continue
            if bool(X2.ctype & TYPE_TUNER) or (
                X2.ctype & (TYPE_SYNCHRO | TYPE_XYZ)
            ):
                total_overlap += 0.3

    for X in deck:
        if X.cname == card.cname:
            continue

        overlap = 0.0

        # 1. 卡名级别协同（NAME_TREATED_AS_SPECIFIC_CARD 的协同路径）
        treat_name = declaration_first_name(card, "TREATED_AS_NAME")
        if treat_name:
            # 2a. C的卡名被当作treated_as_name使用，检查X的效果文本是否涉及treated_as_name
            x_effect_text = (X.cdesc or "")
            if treat_name in x_effect_text or X.cname == treat_name:
                overlap += 0.6  # 卡名级别的间接协同
            # 2b. 若X能检索treated_as_name（精确卡名检索），则X也能检索C
            for x_eff in X.ceffects[ROW_MAIN]:
                for x_atom in x_eff.atoms:
                    if x_atom.type and x_atom.type.startswith("SEARCH"):
                        for sg in (x_atom.scopes_groups or []):
                            for sc in sg:
                                if getattr(sc, 'scope_type', None) == "EXACT_NAME" \
                                        and getattr(sc, 'value', None) == treat_name:
                                    overlap += 1.2  # 精确卡名检索的协同价值
            # 2c. 若X能检索treated_as_name所属字段，则间接覆盖C
            if card.treated_as_archetypes:
                for arch in card.treated_as_archetypes:
                    if arch in X.carchetypes:
                        overlap += 0.3  # 间接字段协同

        total_overlap += overlap

    trait_synergy = total_overlap
    return (trait_synergy, D_size, tuner_overlap, archetype_overlap_total, spirit_penalty)
