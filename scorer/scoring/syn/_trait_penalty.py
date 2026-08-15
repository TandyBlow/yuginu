from model.card import get_trigger_condition

"""_trait_penalty — 由 syn.py 拆出(含 3 巨函数手术产物)"""

from typing import Dict, List, Optional, Set, Tuple

from model.card import (
    Card, TriggerCondition, AtomEffect, ROW_MAIN,
    CostAtom, CostEvent, ScopeCondition, TriggerConstraint,
    TargetType, TimingWord, all_atoms, iter_effect_groups, iter_effect_groups_full,

)


def _trait_apply_field_cycle_penalty(card, deck, trait_synergy, archetype_overlap_total, archetype_synergy_bonus, D_size):
    # ==================== 字段内循环依赖检测（P17修复） ====================
    # 当C的出场依赖事件触发，且D中同字段的其他卡的发动条件也需要同一事件先发生，
    # 则形成循环依赖死锁。此检测扩展现有的SEARCH_ACC链路可行性检查到SYN维度。
    field_cycle_penalty = 1.0
    if card.carchetypes and any(card.ceffects):
        # 收集C的所有触发条件
        C_trigger_conditions = {
            get_trigger_condition(full)
            for _, full, _ in iter_effect_groups_full(card, ROW_MAIN)
            if get_trigger_condition(full) != TriggerCondition.UNKNOWN
        }
        if C_trigger_conditions:
            for arch in card.carchetypes:
                same_arch_cards = [
                    X for X in deck
                    if X.cname != card.cname and arch in X.carchetypes
                ]
                if not same_arch_cards:
                    continue
                dependent_cards = []
                for X in same_arch_cards:
                    for _, x_full, _ in iter_effect_groups_full(X, ROW_MAIN):
                        if get_trigger_condition(x_full) in C_trigger_conditions:
                            dependent_cards.append(X)
                            break
                if not dependent_cards:
                    continue
                # 检查D中是否有独立于此循环之外的启动件
                independent_starters = [
                    X for X in deck
                    if X.cname != card.cname
                    and X not in same_arch_cards
                    and (
                        any(a.type in ("SS_FROM_EXTRA", "SS_FROM_DECK", "SS_SYNCHRO")
                            for a in all_atoms(X, ROW_MAIN))
                        or any(a.type.startswith("SEARCH")
                               for a in all_atoms(X, ROW_MAIN))
                    )
                    and not any(
                        get_trigger_condition(x_full) in C_trigger_conditions
                        for _, x_full, _ in iter_effect_groups_full(X, ROW_MAIN)
                    )
                ]
                if not independent_starters:
                    field_cycle_penalty = min(field_cycle_penalty, 0.3)
                elif len(independent_starters) < 3:
                    field_cycle_penalty = min(field_cycle_penalty, 0.7)
    if field_cycle_penalty < 1.0:
        # archetype_synergy_bonus 是 trait_synergy 中与字段相关的部分（效果驱动，未归一化）
        trait_synergy_arch_part = archetype_synergy_bonus
        trait_synergy = (
            trait_synergy_arch_part * field_cycle_penalty
            + (trait_synergy - trait_synergy_arch_part)
        )
    return trait_synergy


def _trait_apply_lone_attacker_discount(card, trait_synergy, archetype_overlap_total, D_size):
    # ==================== P50-FIX-6: lone_attacker_discount（ATK价值的上下文折扣） ====================
    # 当C有NEGATIVE_AURA限制其他怪兽攻击时（如"其他的自己怪兽不能攻击宣言"），
    # C的ATK从"额外打点"变为"唯一打点"——在场时牺牲了其他怪兽的战斗输出。
    has_attack_restriction_aura = any(
        get_trigger_condition(full) != TriggerCondition.UNKNOWN
        and get_trigger_condition(full).name == "PASSIVE"
        and any(
            a.type == "NEGATIVE_AURA"
            and (a.aura_type == "CANNOT_ATTACK" if hasattr(a, 'aura_type') and a.aura_type else True)
            for a in atoms
        )
        for _, full, atoms in iter_effect_groups_full(card, ROW_MAIN)
    )
    if has_attack_restriction_aura:
        lone_attacker_discount = 0.75
        if card.catk and card.catk >= 3000:
            lone_attacker_discount = 0.85
        elif card.catk and card.catk >= 2500:
            lone_attacker_discount = 0.80
        # 折扣应用于trait_synergy中代表"多怪兽协同"的字段匹配部分
        arch_match_part = archetype_overlap_total / max(D_size - 1, 1)
        trait_synergy = (
            arch_match_part * lone_attacker_discount
            + (trait_synergy - arch_match_part)
        )
    return trait_synergy
