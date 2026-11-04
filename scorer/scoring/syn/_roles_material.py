from model.card import get_trigger_condition

"""_roles_material — 由 syn.py 拆出(含 3 巨函数手术产物)"""

from database.card_db import TYPE_TRAP
from typing import Dict, List, Optional, Set, Tuple

from model.card import (
    Card, TriggerCondition, AtomEffect, ROW_MAIN,
    CostAtom, CostEvent, ScopeCondition, TriggerConstraint,
    TargetType, TimingWord, all_atoms, iter_effect_groups, iter_effect_groups_full,
    meta_value,

)
from database.card_db import TYPE_COUNTER, TYPE_FUSION, TYPE_LINK


def _classify_material_roles(card, deck, roles):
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

    # ============ R17: FusionPayout ============
    # §5.5 R17: FUSION + ON_FUSION_SUMMON + 2+ types of output
    if card.ctype & TYPE_FUSION:
        for _, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
            if get_trigger_condition(full) == TriggerCondition.ON_FUSION_SUMMON:
                payout_types = set()
                for a in atoms:
                    at = a.type or ""
                    if at.startswith("LP_DAMAGE"): payout_types.add("burn")
                    if at in ("DESTROY", "BANISH", "BOUNCE", "SEND_TO_GY"): payout_types.add("removal")
                    if at.startswith("SEARCH") or at.startswith("DRAW"): payout_types.add("search")
                    if at.startswith("SS_"): payout_types.add("summon")
                    if at.startswith("RECOVER"): payout_types.add("recover")
                if len(payout_types) >= 2:
                    roles.append("FusionPayout")
                    break
    
    # ============ R18: LinkClimber ============
    # §5.5 R18: LINK + link_rating ≤ 3 + (ON_LINK_SUMMON + REMOVAL/SEARCH)
    # 两种并列条件：
    #   a. 素材转化+去除：ON_LINK_SUMMON + REMOVAL ≥ 1 + specificity ≥ 0.4（素材要求不苛刻）
    #   b. 素材转化+资源：ON_LINK_SUMMON + DRAW/SEARCH/RECOVER ≥ 1
    _lc_removal_types = {"DESTROY", "BANISH", "BANISH_FACEDOWN", "SPIN", "BOUNCE", "TRIBUTE", "SEND_TO_GY", "DESTROY_MASS", "BOUNCE_MASS"}
    if card.ctype & TYPE_LINK and card.clink and card.clink <= 3:
        for _, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
            if get_trigger_condition(full) == TriggerCondition.ON_LINK_SUMMON:
                # 条件a：去除 + 素材要求不苛刻（specificity ≥ 0.4）
                has_removal_lc = any(a.type in _lc_removal_types for a in atoms)
                spec_ok = False
                try:
                    spec_ok = card.material_specificity >= 0.4
                except Exception:
                    spec_ok = True  # 无法获取specificity时不阻断
                cond_a = has_removal_lc and spec_ok
                # 条件b：DRAW/SEARCH/RECOVER ≥ 1
                cond_b = any(a.type and (a.type.startswith("SEARCH") or a.type.startswith("DRAW") or a.type.startswith("RECOVER")) for a in atoms)
                if cond_a or cond_b:
                    roles.append("LinkClimber")
                    break
    
    # ============ R19: TributeFodder ============
    # §5.5 祭品提供件：TRIBUTE_SUBSTITUTE_DOUBLE
    if any(a.type == "TRIBUTE_SUBSTITUTE_DOUBLE" for a in row_atoms):
        roles.append("TributeFodder")
    
    # ============ R20: GenericMaterialFodder（泛用素材件·P37新增·通常怪兽覆盖修复）============
    # §5.5 R20: 核心价值在于无特殊效果但等级/种族/属性适合作为D中其他怪兽的素材
    # 判定条件（spec §5.5 R20）：
    # 1. C 无任何正面效果原子（或仅 BATTLE_STAT_VALUE）
    # 2. C.card_type == MONSTER
    # 3. C 的等级/种族/属性组合在 D 中有至少1张卡可将C用作素材（scoring层check）
    if card.card_type_name == "MONSTER":
        # 条件1：仅BATTLE_STAT_VALUE原子或无正面效果原子
        has_only_battle_stat_or_empty = True
        for a in row_atoms:
            if a.type and a.type != "BATTLE_STAT_VALUE":
                has_only_battle_stat_or_empty = False
                break
        if has_only_battle_stat_or_empty:
            # 条件2已满足（card_type == MONSTER）
            # 排除已被core角色覆盖的卡（Starter/Extender/Searcher等已有atomic处理）
            if "Starter" not in roles and "Extender" not in roles and "Searcher" not in roles:
                roles.append("GenericMaterialFodder")
    
    # ============ 原有补充角色 (P22之前已存在的) ============
    if card.ctype & TYPE_COUNTER:
        roles.append("CounterTrap")
    if has_removal and card.card_type_name == "SPELL":
        roles.append("SpellRemoval")
    
    # ============ R21: SacrificeOutlet (P52-FIX-6) ============
    has_sacrifice_cost = any(c.type in ("COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY", "COST_DESTROY_OWN", "COST_TRIBUTE") for c in row_costs)
    if has_sacrifice_cost and icp_raw < 1.0:
        # D中≥2张卡可被cost事件触发
        cost_events = {"ON_SENT_TO_GY", "ON_DESTROYED", "ON_TRIBUTED", "ON_BANISHED"}
        triggerable_count = sum(1 for other in deck if other.cname != card.cname
                               for _, o_full, _ in iter_effect_groups_full(other, ROW_MAIN)
                               if get_trigger_condition(o_full).name in cost_events)
        if triggerable_count >= 2:
            roles.append("SacrificeOutlet")
    
    # ============ R22: SelfSacrificingProtector (P57-FIX-4) ============
    has_protect_others = any(
        a.type and ("NEGATE" in a.type or a.type.startswith("DESTROY_SUBSTITUTE")) and a.protection_target in ("SCOPE_OTHERS", "SCOPE_ALL")
        for a in row_atoms
    )
    has_self_sacrifice = any(
        a.self_destruct_consequence for a in row_atoms
    ) or any(c.type in ("COST_DESTROY_SELF", "COST_TRIBUTE_SELF") for c in row_costs)
    if has_protect_others and has_self_sacrifice:
        roles.append("SelfSacrificingProtector")




# ===== 以下为 syn.py 原有函数（保留） =====
