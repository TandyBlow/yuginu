"""_trait_core — 由 syn.py 拆出(含 3 巨函数手术产物)"""

from typing import Dict, List, Optional, Set, Tuple

from model.card import (
    Card, CardType, MonsterType, Effect, TriggerCondition, AtomEffect,
    CostAtom, CostEvent, ScopeCondition, TriggerConstraint,
    TargetType, TimingWord,
)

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
    trait_synergy += archetype_synergy_bonus / max(D_size - 1, 1)
    trait_synergy = _trait_apply_scarcity_bonus(card, deck, card_db, trait_synergy, D_size)
    trait_synergy = _trait_apply_ability_tag_penalty(card, deck, trait_synergy, tuner_overlap, D_size)
    trait_synergy = _trait_apply_field_cycle_penalty(card, deck, trait_synergy, archetype_overlap_total, archetype_synergy_bonus, D_size)
    trait_synergy = _trait_apply_lone_attacker_discount(card, trait_synergy, archetype_overlap_total, D_size)
    trait_synergy += spirit_penalty
    trait_synergy = _trait_named_reference_synergy(card, deck, trait_synergy, D_size)
    return max(trait_synergy, 0.0)


def _extract_delta_level(card_obj):
    """从LEVEL_CHANGE_SELF原子中提取等级变化量（上升为正，下降为负）"""
    for eff in card_obj.effects:
        for atom in eff.atoms:
            if atom.type == "LEVEL_CHANGE_SELF":
                if hasattr(atom, 'quantity') and atom.quantity:
                    return int(atom.quantity)
                if hasattr(atom, 'base_value') and atom.base_value:
                    return int(atom.base_value)
    return 0


def _trait_overlap_core(card, deck, card_db):
    from model.card import MonsterType

    D_size = len(deck)
    if D_size <= 1:
        return 0.0

    # === P50-FIX-3: field_slot_conflict_discount（字段互斥对trait_synergy的负向修正）===
    # 当C.field_slot_limits非空时，同字段卡之间的trait_synergy不能线性加和
    # 因为共字段怪兽彼此竞争同一出场槽位，投入越多冲突越严重，边际协同递减
    _arch_conflict_discounts: Dict[str, float] = {}
    if card.field_slot_limits and card.archetypes:
        for arch in card.archetypes:
            if arch in card.field_slot_limits:
                limit = card.field_slot_limits[arch]
                if limit == 1:
                    discount = 0.40   # 最严重：同字段卡几乎互斥
                elif limit == 2:
                    discount = 0.60   # 中等冲突
                elif limit == 3:
                    discount = 0.75   # 轻微冲突
                else:
                    discount = 0.85   # limit≥4，轻度折扣
                _arch_conflict_discounts[arch] = discount

    # === P41-12: Spirit矛盾检测 ===
    is_spirit_eff = card.is_spirit or card.inferred_spirit
    spirit_penalty = -0.35 if is_spirit_eff else 0.0

    # 收集C的所有原子类型（用于LEVEL_CHANGE路径）
    all_atom_types = set()
    for eff in card.effects:
        for atom in eff.atoms:
            if atom.type:
                all_atom_types.add(atom.type)
    
    has_level_change_self = "LEVEL_CHANGE_SELF" in all_atom_types
    has_level_change_other = "LEVEL_CHANGE_OTHER" in all_atom_types


    delta_level = _extract_delta_level(card) if has_level_change_self else 0

    # 收集D中的调整怪兽和非调整怪兽（用于LEVEL_CHANGE_SELF路径）
    d_tuners = [X for X in deck if X.name != card.name and X.is_tuner and X.level is not None]
    d_synchros = [X for X in deck if X.name != card.name
                  and X.monster_type is not None
                  and X.monster_type.name == "SYNCHRO"
                  and X.level is not None]

    # ==================== 主循环 ====================
    total_overlap = 0.0
    tuner_overlap = 0.0      # P17: 记录能力标签相关overlap
    archetype_overlap_total = 0.0  # P17-fix: 记录字段匹配overlap（用于循环依赖惩罚）

    for X in deck:
        if X.name == card.name:
            continue

        overlap = 0.0

        # 1. 字段匹配（共字段）——含P50-FIX-3 field_slot_conflict_discount
        for arch in card.archetypes:
            if arch in X.archetypes:
                _discount = _arch_conflict_discounts.get(arch, 1.0)
                overlap += 1.0 * _discount
                archetype_overlap_total += 1.0 * _discount

        # 2. 卡名级别协同（NAME_TREATED_AS_SPECIFIC_CARD 的协同路径）
        if card.treated_as_name:
            # 2a. C的卡名被当作treated_as_name使用，检查X的效果文本是否涉及treated_as_name
            x_effect_text = (X.effect_text or "")
            if card.treated_as_name in x_effect_text or X.name == card.treated_as_name:
                overlap += 0.6  # 卡名级别的间接协同
            # 2b. 若X能检索treated_as_name（精确卡名检索），则X也能检索C
            for x_eff in X.effects:
                for x_atom in x_eff.atoms:
                    if x_atom.type and x_atom.type.startswith("SEARCH"):
                        for sg in (x_atom.scopes_groups or []):
                            for sc in sg:
                                if getattr(sc, 'scope_type', None) == "EXACT_NAME" \
                                        and getattr(sc, 'value', None) == card.treated_as_name:
                                    overlap += 1.2  # 精确卡名检索的协同价值
            # 2c. 若X能检索treated_as_name所属字段，则间接覆盖C
            if card.treated_as_archetypes:
                for arch in card.treated_as_archetypes:
                    if arch in X.archetypes:
                        overlap += 0.3  # 间接字段协同

        # 3. 基本属性匹配
        if card.race and X.race and card.race == X.race:
            overlap += 0.5  # 共种族
        if card.attribute and X.attribute and card.attribute == X.attribute:
            overlap += 0.5  # 共属性
        # 等级/阶级交叉匹配
        if card.level is not None and X.level is not None and card.level == X.level:
            overlap += 0.8  # 共等级（同调素材兼容、仪式解放兼容）
        if card.rank is not None and X.level is not None and card.rank == X.level:
            overlap += 0.8  # 超量怪兽阶级=主卡组怪兽等级（超量素材兼容）
        if card.level is not None and X.rank is not None and card.level == X.rank:
            overlap += 0.8  # 主卡组怪兽等级=超量怪兽阶级（反向素材兼容）
        if card.rank is not None and X.rank is not None and card.rank == X.rank:
            overlap += 0.6  # 同阶级超量怪兽（可叠放升阶）

        # 4. 调整兼容性
        if card.is_tuner and not X.is_tuner:
            c_lv = card.level
            x_lv = X.level
            if c_lv is not None and x_lv is not None and c_lv + x_lv <= 12:
                overlap += 0.5  # 同调兼容
                tuner_overlap += 0.5  # P17: 计入能力标签overlap

        # 5. 等级变更协同（LEVEL_CHANGE_SELF）
        if has_level_change_self and delta_level != 0:
            c_lv = card.level
            if c_lv is not None:
                for synchro_card in d_synchros:
                    target_level = synchro_card.level
                    if target_level is None:
                        continue
                    for tuner_card in d_tuners:
                        t_lv = tuner_card.level
                        if t_lv is None:
                            continue
                        base_sum = c_lv + t_lv  # 自然等级和
                        adjusted_sum = (c_lv + delta_level) + t_lv  # 变更后等级和
                        # 若自然等级无法凑出目标，但变更后等级可以→关键等级对齐协同
                        if base_sum != target_level and adjusted_sum == target_level:
                            overlap += 0.6
                        # 若自然等级可以凑出目标，变更后也可以→冗余但保留等级灵活性
                        elif base_sum == target_level and adjusted_sum == target_level:
                            overlap += 0.2

        # 6. 等级变更协同（LEVEL_CHANGE_OTHER）
        if has_level_change_other:
            for X2 in deck:
                if X2.name == card.name:
                    continue
                if X2.is_tuner or (
                    X2.monster_type is not None
                    and X2.monster_type.name in {"SYNCHRO", "XYZ"}
                ):
                    overlap += 0.3  # 等级操作支援协同（spec: X2 ≠ C 仅排除C，含当前X自身）

        total_overlap += overlap

    # ==================== 归一化 ====================
    trait_synergy = total_overlap / max(D_size - 1, 1)
    return (trait_synergy, D_size, tuner_overlap, archetype_overlap_total, spirit_penalty)
