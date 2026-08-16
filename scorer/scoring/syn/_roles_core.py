"""_roles_core — 由 syn.py 拆出(含 3 巨函数手术产物)"""

from database.card_db import TYPE_MONSTER, TYPE_TRAP
from typing import Dict, List, Optional, Set, Tuple

from model.card import (
    Card, TriggerCondition, AtomEffect, ROW_MAIN,
    CostAtom, CostEvent, ScopeCondition, TriggerConstraint,
    TargetType, TimingWord, all_atoms, iter_effect_groups, iter_effect_groups_full,
    meta_value, declaration_names, get_trigger_condition,

)


from ._roles_aux import _classify_aux_roles
from ._roles_material import _classify_material_roles

def classify_roles_full(card: Card, deck: List[Card]) -> List[str]:
    """R1~R22 精确角色分类 —— 逐条对应 §5.5"""
    roles: List[str] = []
    _classify_core_roles(card, deck, roles)
    _classify_aux_roles(card, deck, roles)
    _classify_material_roles(card, deck, roles)
    return list(set(roles))


def _classify_core_roles(card, deck, roles):
    # 收集原子统计
    # 收集原子统计
    row_atoms = list(all_atoms(card, ROW_MAIN))
    row_costs = [c for _, full, _ in iter_effect_groups_full(card, ROW_MAIN) for c in meta_value(full, 'COSTS', [])]
    atom_types = {a.type for a in row_atoms if a.type}
    cost_types = {c.type for c in row_costs}
    
    has_negate = any(t and t.startswith("NEGATE") for t in atom_types)
    has_removal = any(t in ("DESTROY", "BANISH", "BANISH_FACEDOWN", "SPIN", "BOUNCE", "TRIBUTE", "SEND_TO_GY", "DESTROY_MASS", "BOUNCE_MASS") for t in atom_types)
    has_lock = any(t and t.startswith("LOCK") for t in atom_types)
    has_search = any(t and (t.startswith("SEARCH") or t == "SELECT_ADD_TO_HAND") for t in atom_types)
    has_recover = any(t and t.startswith("RECOVER") for t in atom_types)
    has_ss_self = any(t in ("SS_SELF_FROM_HAND", "SS_SELF_FROM_GY", "SS_SELF_FROM_BANISH", "SS_SELF_FROM_HAND_GY", "SS_SELF_FROM_PENDULUM_ZONE") for t in atom_types)
    has_ss_deck = any(t == "SS_FROM_DECK" for t in atom_types)
    has_atk_gain = any(t and t.startswith("ATK_GAIN") for t in atom_types)
    has_def_gain = any(t and t.startswith("DEF_GAIN") for t in atom_types)
    has_protect = any(t and ("IMMUNE" in t or t.startswith("DESTROY_SUBSTITUTE") or "UNAFFECTED" in t) for t in atom_types)
    has_destroy_sub = any(t and t.startswith("DESTROY_SUBSTITUTE") for t in atom_types)
    
    # Quick Effect / SS2检测
    has_quick = any(meta_value(full, 'SPELL_SPEED', 1) >= 2 for _, full, _ in iter_effect_groups_full(card, ROW_MAIN))
    has_quick_effect = any(meta_value(full, 'QUICK_EFFECT', False) for _, full, _ in iter_effect_groups_full(card, ROW_MAIN))
    is_trap = card.ctype & TYPE_TRAP

    # ICP估算（用于Garnet判定）
    icp_raw = sum(abs(a.base_value) for a in row_atoms if a.type and a.base_value != 0.0 and not a.is_multiplier)

    # ============ R1: Starter ============
    # §5.5 R1: SS_FROM_DECK ≥ 1, OR (SEARCH ≥ 1 AND SS_SELF ≥ 1)
    if has_ss_deck:
        roles.append("Starter")
    elif has_search and has_ss_self:
        roles.append("Starter")
    # 魔法/陷阱卡能特召怪兽也是Starter
    elif card.card_type_name in ("SPELL", "TRAP") and any(t and t.startswith("SS_") for t in atom_types):
        roles.append("Starter")
    
    # ============ R2: Extender ============
    # §5.5 R2: SS_SELF_FROM_HAND/GY/BANISH/PENDULUM_ZONE/HAND_GY
    if has_ss_self:
        roles.append("Extender")
    
    # ============ R3: Searcher ============
    # §5.5 R3: SEARCH_DECK ≥ 1 (any type)
    if has_search:
        roles.append("Searcher")
    
    # ============ R4: EndBoard ============
    # §5.5 R4: (Quick Effect OR spell_speed ≥ 2 OR trap) AND (NEGATE ≥ 1 OR REMOVAL ≥ 1 OR LOCK ≥ 1)
    # OR passive protection covering others
    # OR PASSIVE + LOCK = Floodgate
    is_endboard = False
    if (has_quick or has_quick_effect or is_trap) and (has_negate or has_removal or has_lock):
        is_endboard = True
    # PASSIVE + LOCK = Floodgate → EndBoard（软终端判定移至_calc_role_score）
    for _, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
        if get_trigger_condition(full) == TriggerCondition.PASSIVE:
            for a in atoms:
                if a.type and a.type.startswith("LOCK"):
                    is_endboard = True
    # 陷阱卡天然对方回合可用
    if is_trap and (has_negate or has_removal):
        is_endboard = True
    if is_endboard:
        roles.append("EndBoard")
    
    # ============ R5: Handtrap ============
    # §5.5 R5: spell_speed ≥ 2 AND 从手卡发动 AND (NEGATE ≥ 1 OR REMOVAL ≥ 1)
    # 2026-08-16: 旧用 FROM_HAND_MENTION（'从手卡' in cond+cost）只判"提及从手卡"，
    # 场上卡带手卡丢弃代价被误判为手坑。改为"从手卡发动"精确信号：
    #   ACTIVATION_SOURCE==HAND（自弃手卡为代价发动，灰流丽型）或 can_activate_from_hand（"可以从手卡发动"）。
    is_handtrap = False
    for _, full, _ in iter_effect_groups_full(card, ROW_MAIN):
        if meta_value(full, 'SPELL_SPEED', 1) >= 2:
            _asrc = getattr(meta_value(full, 'ACTIVATION_SOURCE', None), 'name', '')
            _fha = meta_value(full, 'FROM_HAND_ACTIVATION', None) or {}
            acts_from_hand = (_asrc == 'HAND') or bool(_fha.get('can_activate_from_hand'))
            if acts_from_hand:
                if has_negate or has_removal:
                    is_handtrap = True
    if is_handtrap and card.ctype & TYPE_MONSTER:
        roles.append("Handtrap")
    
    # ============ R6: Recovery ============
    # §5.5 R6: RECOVER ≥ 1 or SS_SELF_FROM_GY/BANISH ≥ 1
    has_gy_ss = any(t in ("SS_SELF_FROM_GY", "SS_SELF_FROM_BANISH", "SS_SELF_FROM_HAND_GY") for t in atom_types)
    if has_recover or has_gy_ss:
        roles.append("Recovery")
    
    # ============ R7: BoardBreaker ============
    # §5.5 R7: REMOVAL ≥ 2, OR (REMOVAL ≥ 1 AND non-targeting AND "全部"), OR (REMOVAL ≥ 1 AND scope泛用单点)
    removal_count = sum(a.quantity for a in row_atoms if a.type in ("DESTROY", "BANISH", "BANISH_FACEDOWN", "SPIN", "BOUNCE", "TRIBUTE", "SEND_TO_GY", "DESTROY_MASS", "BOUNCE_MASS"))
    has_mass = any(a.type in ("DESTROY_MASS", "BOUNCE_MASS") for a in row_atoms)
    has_non_target = any(meta_value(full, 'TARGETS_HOW', TargetType.NOT_APPLICABLE).name == "NON_OBJECT" for _, full, _ in iter_effect_groups_full(card, ROW_MAIN))
    # 检查 scope 中是否包含 ANY_CARD（场上任意1张，泛用单点去除）
    has_any_card_scope = any(
        any(s.scope_type in ("ANY_CARD", "ANY_MONSTER") for s in sg)
        for a in row_atoms if a.type in ("DESTROY", "BANISH", "BANISH_FACEDOWN", "SPIN", "BOUNCE", "SEND_TO_GY")
        for sg in (a.scopes_groups or [])
    )
    if removal_count >= 2 or has_mass:
        roles.append("BoardBreaker")
    elif has_removal and has_non_target and has_mass:
        roles.append("BoardBreaker")
    elif has_removal and has_any_card_scope:
        roles.append("BoardBreaker")
    
    # ============ R8: Garnet ============
    # §5.5 R8: D中≥2张其他卡精确卡名引用 AND ICP < 2.0 AND 无自跳
    named_ref_count = sum(1 for other in deck if other.cname != card.cname and card.cname in declaration_names(other, "NAME_REFERENCE"))
    if named_ref_count >= 2 and icp_raw < 2.0 and not has_ss_self:
        roles.append("Garnet")
