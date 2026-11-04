from model.card import get_trigger_condition

"""_isd_calc — 由 acc.py 拆出"""


from database.card_db import TYPE_MONSTER, TYPE_SPIRIT, TYPE_GEMINI, TYPE_PENDULUM
from scoring.isd_extensions import (
    ritual_isd_adjustment, ritual_source_restriction_multiplier, token_closed_loop_bonus,
    gemini_dual_state_isd, union_equip_state_vul, trap_monster_dual_type_icp,
    toon_isd_adjustment, toon_isd_multiplier, xyz_change_path_bonus, counter_atk_estimate,
    xyz_change_path_isd, grave_vulnerability_bonus,
    demand_driven_accessibility_bonus, find_synchro_combinations,
    summon_rule_cost_feasibility, summon_rule_cost_ease,
    tribute_accessibility, tribute_accessibility_by_atk_def,
    banished_multi_step_isd, calculate_conditional_ISD,
    event_driven_isd,
    named_card_requirement_isd_penalty,
    two_stage_gy_banish_isd,
    apply_use_restriction_with_xyz_change_exemption,
    calculate_summon_method_availability,
    calculate_material_reachability,
    calculate_material_reachability_normalized,
    calculate_material_availability,
    calculate_extra_deck_accessibility,
)
from probability_tables import PENDULUM_PLACEMENT_ISD, ZONE_OCCUPANCY_PROBS
from typing import Dict, List, Optional, Set, Tuple

from model.card import Card, TriggerCondition, SummonOrigin, TriggerSubject, AmplificationConditionType, StapleCard, Lock, has_declaration, declaration_pairs, ROW_MAIN, ROW_PENDULUM, iter_effect_groups, iter_effect_groups_full, meta_value
from database.card_db import TYPE_FUSION, TYPE_SYNCHRO, TYPE_XYZ, TYPE_LINK, TYPE_RITUAL
from utils import clamp
import re
from ._isd_small_b import _apply_dynamic_specificity
from ._isd_nm import _isd_non_monster
from ._isd_srs import _isd_summon_rule_self
from ._isd_mdb import _isd_main_deck_base
from ._isd_ed import _isd_extra_deck

def _calculate_isd(card: Card, deck: List[Card]) -> float:
    """出场难度 (Inherent Summoning Difficulty)，得分越高越容易出场"""
    base = 10.0

    if not (card.ctype & TYPE_MONSTER):
        return _isd_non_monster(card, deck)

    if card.ctype & (TYPE_FUSION | TYPE_SYNCHRO | TYPE_XYZ | TYPE_LINK):
        return _isd_extra_deck(card, deck)

    # 主卡组怪兽
    # P53-ARCH-9: SUMMON_RULE_SELF ISD路径
    # 2026-08-11 Type2 拆分：主卡组自召怪兽现为 INHERENT_SUMMON 触发。
    # 2026-08-13 迁移：Type 1 SUMMON_RULE 迁为 CANNOT_SPECIAL_SUMMON_EXCEPT_OWN_METHOD
    # 声明原子（ceffects[0]），不再出现在 row1；Type 2 INHERENT_SUMMON 保留 row1 读取。
    is_summon_rule_self = (
        has_declaration(card, "CANNOT_SPECIAL_SUMMON_EXCEPT_OWN_METHOD")
        or any(
            get_trigger_condition(full) == TriggerCondition.INHERENT_SUMMON
            for _, full, _ in iter_effect_groups_full(card, ROW_MAIN)
        )
    )
    if is_summon_rule_self and has_declaration(card, "CANNOT_NORMAL_SUMMON") and not (card.ctype & (TYPE_FUSION | TYPE_SYNCHRO | TYPE_XYZ | TYPE_LINK)):
        return _isd_summon_rule_self(card, deck)

    base, _isd_tribute_base, _tribute_ease_val = _isd_main_deck_base(card, deck)

    # ISD扩展修正
    # P41-5/P45-GAP-RITUAL: 仪式怪兽使用独立ISD公式（spec §4.1.1）
    if card.ctype & TYPE_RITUAL:
        base = ritual_isd_adjustment(card, deck)
        base *= ritual_source_restriction_multiplier(card)
        if bool(card.ctype & TYPE_SPIRIT):
            base *= 0.80
        has_ignition_from_hand = any(
            get_trigger_condition(full) == TriggerCondition.IGNITION_FROM_HAND
            for _, full, _ in iter_effect_groups_full(card, ROW_MAIN)
        )
        if has_ignition_from_hand:
            base = max(base, 10.0)
        else:
            has_self_ss = any(
                a.type in ("SS_SELF_FROM_GY", "SS_SELF_FROM_HAND_GY", "SS_SELF_FROM_BANISH")
                for m, atoms in iter_effect_groups(card, ROW_MAIN) for a in atoms
            )
            if has_self_ss:
                base = max(base, 8.5)
    else:
        base += 0.0
    base += token_closed_loop_bonus(card, deck)
    if bool(card.ctype & TYPE_GEMINI):
        base = gemini_dual_state_isd(card, deck)
    base += union_equip_state_vul(card, deck)
    base += trap_monster_dual_type_icp(card, deck)
    base *= toon_isd_multiplier(card, deck)
    apply_use_restriction_with_xyz_change_exemption(card, deck)
    xyz_isd = xyz_change_path_isd(card, deck)
    if xyz_isd > 0:
        base = max(base, xyz_isd)
    base += grave_vulnerability_bonus(card, deck)
    base += counter_atk_estimate(card, deck)
    base += find_synchro_combinations(card, deck)
    multi_step_isd = banished_multi_step_isd(card, deck)
    if multi_step_isd > 0:
        base = max(base, multi_step_isd)

    # §4.1.2: 灵摆怪兽双路径ISD
    if card.ctype & TYPE_PENDULUM and any(True for _ in iter_effect_groups_full(card, ROW_PENDULUM)):
        from scoring.isd_extensions import calculate_pendulum_summon_availability
        psa = calculate_pendulum_summon_availability(card, deck)
        pendulum_summon_isd = 7.0 + 3.0 * (psa - 0.7) / 0.3
        if pendulum_summon_isd > base:
            base = pendulum_summon_isd
        base = max(base, PENDULUM_PLACEMENT_ISD)

    # P50-FIX-7: ISD同字段出场冲突修正
    _slot_limits = dict(declaration_pairs(card, "FIELD_SLOT_LIMIT"))
    for archetype in card.carchetypes:
        if archetype in _slot_limits:
            limit = _slot_limits[archetype]
            same_arch_in_D = [other for other in deck if other.cname != card.cname and archetype in other.carchetypes]
            if same_arch_in_D:
                conflict_probability = min(0.6, len(same_arch_in_D) / max(len(deck), 1) * 3)
                conflict_penalty = 1.0 - conflict_probability * 0.6
                base *= conflict_penalty
                base = max(base, 1.5)

    # P51-ARCH-4: ISD条件性成本因子
    conditional_isd = calculate_conditional_ISD(card, deck)
    if conditional_isd > 0:
        base = max(base, conditional_isd)

    # P36新增·出场即自毁型怪兽 ISD 折扣
    has_self_destruct_on_summon = False
    has_grave_trigger_for_value = False
    for _, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
        if get_trigger_condition(full) in (TriggerCondition.ON_SUMMON, TriggerCondition.ON_NORMAL_SUMMON):
            for atom in atoms:
                if atom.type in ("DESTROY", "DESTROY_MASS") and atom.target_owner.name == "OWN":
                    has_self_destruct_on_summon = True
                    break
            if has_self_destruct_on_summon:
                break
    if has_self_destruct_on_summon:
        for _, full, _ in iter_effect_groups_full(card, ROW_MAIN):
            if get_trigger_condition(full) in (
                TriggerCondition.ON_DESTROYED,
                TriggerCondition.ON_SENT_TO_GY,
                TriggerCondition.ON_DESTROYED_BY_OWN,
                TriggerCondition.ON_SENT_TO_GY_BY_OWN,
            ):
                has_grave_trigger_for_value = True
                break
        if has_grave_trigger_for_value:
            self_destruct_discount = 0.80
        else:
            self_destruct_discount = 0.65
        has_ignition_from_hand = any(
            get_trigger_condition(full) == TriggerCondition.IGNITION_FROM_HAND
            for _, full, _ in iter_effect_groups_full(card, ROW_MAIN)
        )
        has_ss_self_from_hand = any(
            a.type == "SS_SELF_FROM_HAND" and "HAND" in a.source_locations
            for m, atoms in iter_effect_groups(card, ROW_MAIN) for a in atoms
        )
        has_self_ss = any(
            a.type in ("SS_SELF_FROM_GY", "SS_SELF_FROM_HAND_GY", "SS_SELF_FROM_BANISH")
            for m, atoms in iter_effect_groups(card, ROW_MAIN) for a in atoms
        )
        has_hand_modifier = any(
            meta_value(full, 'ISD_MODIFIER', '') == "can_activate_from_hand"
            for _, full, _ in iter_effect_groups_full(card, ROW_MAIN)
        )
        has_ss_path = (has_ignition_from_hand or has_ss_self_from_hand
                       or has_self_ss or has_hand_modifier)
        if not has_ss_path:
            base *= self_destruct_discount
        else:
            level = card.clevel or 4
            tribute_isd = _isd_tribute_base
            if level and level >= 5 and not has_declaration(card, "CANNOT_NORMAL_SUMMON"):
                tribute_isd = tribute_isd + (10.0 - tribute_isd) * _tribute_ease_val
            discounted_tribute = tribute_isd * self_destruct_discount
            base = max(discounted_tribute, base)

    # P37新增·出场后最小预期收益修正
    try:
        from scoring.eff import _calculate_icp_raw
        icp_raw_ex_cost = _calculate_icp_raw(card, deck)
        if icp_raw_ex_cost < 1.0:
            low_value_discount = 0.5 + 0.5 * (icp_raw_ex_cost / 1.0)
            base *= low_value_discount
    except ImportError:
        pass

    # P49-FIX-3·两段式出场路径
    base = two_stage_gy_banish_isd(card, deck, base)

    # P17修复·事件触发型特殊召唤 ISD 模型
    event_isd = event_driven_isd(card, deck)
    if event_isd > 0.0:
        base = event_isd

    return clamp(base, 1, 10)
