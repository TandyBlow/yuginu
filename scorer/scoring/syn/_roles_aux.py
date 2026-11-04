"""_roles_aux — 由 syn.py 拆出(含 3 巨函数手术产物)"""

from database.card_db import TYPE_MONSTER, TYPE_TRAP, TYPE_TUNER, TYPE_PENDULUM
from typing import Dict, List, Optional, Set, Tuple

from model.card import (
    Card, TriggerCondition, AtomEffect, ROW_MAIN,
    CostAtom, CostEvent, ScopeCondition, TriggerConstraint,
    TargetType, TimingWord, all_atoms, iter_effect_groups, iter_effect_groups_full,
    meta_value, get_trigger_condition,

)


def _classify_aux_roles(card, deck, roles):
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

    # ============ R9: Buffer ============
    # §5.5 R9: ATK_GAIN ≥ 1 OR DEF_GAIN ≥ 1
    # 注意：若C已被归类为其他角色（R1~R8）→优先保留已有角色，Buffer仅用于未被R1~R8覆盖的卡
    if (has_atk_gain or has_def_gain) and not any(r in roles for r in ("Starter", "Extender", "Searcher", "EndBoard", "Handtrap", "Recovery", "BoardBreaker", "Garnet")):
        roles.append("Buffer")
    
    # ============ R10: Utility ============
    # §5.5 R10: 有正面原子但不在R1-R9中
    if not roles and any(a.base_value > 0 and not a.is_multiplier for a in row_atoms):
        roles.append("Utility")
    
    # ============ R11: Beatstick ============
    # §5.5 R11: ATK ≥ 2500 AND no NEGATE AND no SS≥2 REMOVAL AND R1-R8 false
    if card.ctype & TYPE_MONSTER and card.catk and card.catk >= 2500:
        if not has_negate and not (has_removal and has_quick):
            if not any(r in roles for r in ("Starter", "Extender", "Searcher", "EndBoard", "Handtrap", "Recovery", "BoardBreaker", "Garnet")):
                roles.append("Beatstick")
    
    # ============ R12: GrudgeFloater ============
    # §5.5 R12: trigger ∈ {ON_SENT_TO_GY, FLOAT_SENT_TO_GY, AUTO_APPLY_FLAG_THEN_TRIGGER}
    #           AND has SEARCH/SS/RECOVER (非自身特召) AND not R5(Handtrap) or R4(EndBoard)
    for _, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
        if get_trigger_condition(full) in (TriggerCondition.ON_SENT_TO_GY, TriggerCondition.FLOAT_SENT_TO_GY, TriggerCondition.AUTO_APPLY_FLAG_THEN_TRIGGER):
            # 非自身特召：排除 SS_SELF_* 类型原子
            has_resource = any(
                a.type and (
                    a.type.startswith("SEARCH") or
                    a.type.startswith("RECOVER") or
                    (a.type.startswith("SS_") and "SELF" not in a.type)
                )
                for a in atoms
            )
            if has_resource and "Handtrap" not in roles and "EndBoard" not in roles:
                roles.append("GrudgeFloater")
                break

    
    # ============ R13: ScaleProvider ============
    # §5.5 R13: PENDULUM AND (scale ≤ 2 OR scale ≥ 7)
    if card.ctype & TYPE_PENDULUM:
        if card.cplevel <= 2 or card.cplevel >= 7:
            roles.append("ScaleProvider")
    
    # ============ R14: TunerProvider ============
    # §5.5 R14: 调整且具备等级可与 D 凑出至少1个合法同调等级
    if bool(card.ctype & TYPE_TUNER) and card.clevel is not None:
        # 检查 D 中非调整怪兽的等级能否与 C.level 凑出合法同调等级
        can_synchro = False
        for other in deck:
            if other.cname == card.cname:
                continue
            if other.ctype & TYPE_MONSTER and not bool(other.ctype & TYPE_TUNER) and other.clevel is not None:
                # 同调召唤要求：调整 + 非调整 × N，总星级 = 同调怪兽星级
                # 只要调整 + 非调整的级数 ≤ 12（同调怪兽最大星级）即可认为可凑出
                if card.clevel + other.clevel <= 12:
                    can_synchro = True
                    break
        if can_synchro:
            roles.append("TunerProvider")
    
    # ============ R15: MillTrigger ============
    # §5.5 R15: MILL atom (source_locations含DECK) AND can trigger D中ON_SENT_TO_GY/ON_DESTROYED
    has_mill = any(
        a.type and a.type.startswith("MILL")
        and ("DECK" in {loc.upper() for loc in a.source_locations} if a.source_locations else True)
        for a in row_atoms
    )
    if has_mill:
        # 检查该 MILL 可触发 D 中 ≥ 1 张卡的 ON_SENT_TO_GY 或 ON_DESTROYED 效果
        can_trigger_D = False
        for other in deck:
            if other.cname == card.cname:
                continue
            for _, o_full, _ in iter_effect_groups_full(other, ROW_MAIN):
                if get_trigger_condition(o_full) in (
                    TriggerCondition.ON_SENT_TO_GY,
                    TriggerCondition.ON_DESTROYED,
                    TriggerCondition.ON_DESTROYED_BY_OPPONENT,
                    TriggerCondition.ON_SENT_TO_GY_BY_OPPONENT,
                    TriggerCondition.ON_SENT_TO_GY_BY_OWN,
                ):
                    can_trigger_D = True
                    break
            if can_trigger_D:
                break
        if can_trigger_D:
            roles.append("MillTrigger")
    
    # ============ R16: BattlePositionChanger ============
    # §5.5 R16: BATTLE_POSITION_CHANGE atom（任何子类型）且价值 ≥ 0.8
    has_pos_change = any(
        a.type in ("CHANGE_BATTLE_POSITION", "BATTLE_POSITION_CHANGE") and abs(a.base_value) >= 0.8
        for a in row_atoms
    )
    if has_pos_change:
        roles.append("BattlePositionChanger")
