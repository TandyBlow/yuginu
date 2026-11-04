"""_isd_self_destruct — 由 _isd_calc.py 拆出:P36 出场即自毁型怪兽 ISD 折扣。"""

from model.card import Card, TriggerCondition, ROW_MAIN
from model.card import (get_trigger_condition, has_declaration,
                        iter_effect_groups, iter_effect_groups_full, meta_value)
from typing import List


def apply_self_destruct_on_summon_discount(card: Card, base: float,
                                           _isd_tribute_base: float,
                                           _tribute_ease_val: float) -> float:
    """出场即自毁且无出场路径的怪兽打折;有路径的改用折后祭品基准取 max。"""
    has_self_destruct_on_summon = False
    for _, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
        if get_trigger_condition(full) in (TriggerCondition.ON_SUMMON, TriggerCondition.ON_NORMAL_SUMMON):
            for atom in atoms:
                if atom.type in ("DESTROY", "DESTROY_MASS") and atom.target_owner.name == "OWN":
                    has_self_destruct_on_summon = True
                    break
            if has_self_destruct_on_summon:
                break
    if not has_self_destruct_on_summon:
        return base

    has_grave_trigger_for_value = False
    for _, full, _ in iter_effect_groups_full(card, ROW_MAIN):
        if get_trigger_condition(full) in (
            TriggerCondition.ON_DESTROYED,
            TriggerCondition.ON_SENT_TO_GY,
            TriggerCondition.ON_DESTROYED_BY_OWN,
            TriggerCondition.ON_SENT_TO_GY_BY_OWN,
        ):
            has_grave_trigger_for_value = True
            break
    # 离场有遗言补偿→轻折;纯自毁→重折
    self_destruct_discount = 0.80 if has_grave_trigger_for_value else 0.65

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
    return base
