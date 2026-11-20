"""_isd_rules — 主卡组怪兽 ISD 修正栈（声明式规则表）

每条规则 = (名称, 应用方式, 函数)。应用方式:
    add         : base += fn(card, deck)
    mul         : base *= fn(card, deck)
    max_pos     : v = fn(card, deck); v > 0 → base = max(base, v)
    replace     : base = fn(card, deck)
    replace_pos : v = fn(card, deck); v > 0 → base = v
    custom      : base = fn(card, deck, base, tribute_base, ease_val)
                  （复合规则：内部自带条件守卫与 max/乘法组合）

执行顺序即表序。任何顺序调整都是行为变更——调整前必须
`python score_regression.py diff` 确认差异符合预期。
"""

from typing import List
from scoring.isd_extensions import (
    apply_use_restriction_with_xyz_change_exemption, banished_multi_step_isd,
    calculate_conditional_ISD, calculate_pendulum_summon_availability,
    counter_atk_estimate, event_driven_isd, find_synchro_combinations,
    gemini_dual_state_isd, grave_vulnerability_bonus, ritual_isd_adjustment,
    ritual_source_restriction_multiplier, token_closed_loop_bonus,
    toon_isd_multiplier, trap_monster_dual_type_icp, two_stage_gy_banish_isd,
    union_equip_state_vul, xyz_change_path_isd,
)
from probability_tables import PENDULUM_PLACEMENT_ISD, ICP_RAW_FLOOR
from model.card import get_trigger_condition, Card, TriggerCondition, declaration_pairs, ROW_MAIN, ROW_PENDULUM, iter_effect_groups, iter_effect_groups_full
from database.card_db import TYPE_SPIRIT, TYPE_GEMINI, TYPE_PENDULUM, TYPE_RITUAL
from scoring.icp import calculate_icp, icp_to_raw
from ._isd_self_destruct import apply_self_destruct_on_summon_discount


def _rule_ritual(card, deck, base, tribute_base, ease_val):
    # P41-5/P45-GAP-RITUAL: 仪式怪兽使用独立ISD公式（spec §4.1.1）
    if not (card.ctype & TYPE_RITUAL):
        return base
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
    return base


def _rule_gemini(card, deck, base, tribute_base, ease_val):
    if bool(card.ctype & TYPE_GEMINI):
        return gemini_dual_state_isd(card, deck)
    return base


def _rule_use_restriction_xyz_exempt(card, deck, base, tribute_base, ease_val):
    # P54-FIX-4: USE_RESTRICTION 与叠放召唤豁免（迁移后为 no-op，保留调用位）
    apply_use_restriction_with_xyz_change_exemption(card, deck)
    return base


def _rule_pendulum(card, deck, base, tribute_base, ease_val):
    # §4.1.2: 灵摆怪兽双路径ISD
    if not (card.ctype & TYPE_PENDULUM and any(True for _ in iter_effect_groups_full(card, ROW_PENDULUM))):
        return base
    psa = calculate_pendulum_summon_availability(card, deck)
    pendulum_summon_isd = 7.0 + 3.0 * (psa - 0.7) / 0.3
    if pendulum_summon_isd > base:
        base = pendulum_summon_isd
    return max(base, PENDULUM_PLACEMENT_ISD)


def _rule_field_slot_conflict(card, deck, base, tribute_base, ease_val):
    # P50-FIX-7: ISD同字段出场冲突修正
    _slot_limits = dict(declaration_pairs(card, "FIELD_SLOT_LIMIT"))
    for archetype in card.carchetypes:
        if archetype in _slot_limits:
            same_arch_in_D = [other for other in deck if other.cname != card.cname and archetype in other.carchetypes]
            if same_arch_in_D:
                conflict_probability = min(0.6, len(same_arch_in_D) / max(len(deck), 1) * 3)
                conflict_penalty = 1.0 - conflict_probability * 0.6
                base *= conflict_penalty
                base = max(base, 1.5)
    return base


def _rule_self_destruct(card, deck, base, tribute_base, ease_val):
    # P36新增·出场即自毁型怪兽 ISD 折扣
    return apply_self_destruct_on_summon_discount(card, base, tribute_base, ease_val)


def _rule_low_value(card, deck, base, tribute_base, ease_val):
    # P37新增·出场后最小预期收益修正:ICP raw(带 ICP_RAW_FLOOR 下限)<1 → 线性低价值折扣。
    # 原经 scoring.eff._calculate_icp_raw 取值,为保持 acc→eff 单向无依赖,同式直算。
    icp_raw_ex_cost = max(icp_to_raw(calculate_icp(card, deck)), ICP_RAW_FLOOR)
    if icp_raw_ex_cost < 1.0:
        low_value_discount = 0.5 + 0.5 * (icp_raw_ex_cost / 1.0)
        base *= low_value_discount
    return base


def _rule_two_stage_gy_banish(card, deck, base, tribute_base, ease_val):
    # P49-FIX-3·两段式出场路径
    return two_stage_gy_banish_isd(card, deck, base)


def _rule_event_driven(card, deck, base, tribute_base, ease_val):
    # P17修复·事件触发型特殊召唤 ISD 模型
    event_isd = event_driven_isd(card, deck)
    if event_isd > 0.0:
        return event_isd
    return base


#: (名称, 应用方式, 函数) — 顺序即执行顺序，勿随意调整
ISD_RULES = [
    ("ritual_independent_formula", "custom",      _rule_ritual),
    ("token_closed_loop",          "add",         token_closed_loop_bonus),
    ("gemini_dual_state",          "custom",      _rule_gemini),
    ("union_equip_state_vul",      "add",         union_equip_state_vul),
    ("trap_monster_dual_type",     "add",         trap_monster_dual_type_icp),
    ("toon_multiplier",            "mul",         toon_isd_multiplier),
    ("use_restriction_xyz_exempt", "custom",      _rule_use_restriction_xyz_exempt),
    ("xyz_change_path",            "max_pos",     xyz_change_path_isd),
    ("grave_vulnerability",        "add",         grave_vulnerability_bonus),
    ("counter_atk",                "add",         counter_atk_estimate),
    ("synchro_combinations",       "add",         find_synchro_combinations),
    ("banished_multi_step",        "max_pos",     banished_multi_step_isd),
    ("pendulum_dual_path",         "custom",      _rule_pendulum),
    ("field_slot_conflict",        "custom",      _rule_field_slot_conflict),
    ("conditional_cost",           "max_pos",     calculate_conditional_ISD),
    ("self_destruct_discount",     "custom",      _rule_self_destruct),
    ("low_value_discount",         "custom",      _rule_low_value),
    ("two_stage_gy_banish",        "custom",      _rule_two_stage_gy_banish),
    ("event_driven",               "custom",      _rule_event_driven),
]


def apply_isd_rules(card: Card, deck: List[Card], base: float,
                    tribute_base: float, ease_val: float) -> float:
    """按表序应用全部 ISD 修正规则。"""
    for _name, kind, fn in ISD_RULES:
        if kind == "add":
            base += fn(card, deck)
        elif kind == "mul":
            base *= fn(card, deck)
        elif kind == "max_pos":
            v = fn(card, deck)
            if v > 0:
                base = max(base, v)
        elif kind == "replace":
            base = fn(card, deck)
        elif kind == "replace_pos":
            v = fn(card, deck)
            if v > 0:
                base = v
        else:  # custom
            base = fn(card, deck, base, tribute_base, ease_val)
    return base
