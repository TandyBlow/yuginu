from model.card import get_trigger_condition, get_trigger_decl

"""_ti — 由 syn.py 拆出(含 3 巨函数手术产物)"""

from typing import Dict, List, Optional, Set, Tuple

from model.card import (
    Card, TriggerCondition, AtomEffect, ROW_MAIN,
    CostAtom, CostEvent, ScopeCondition, TriggerConstraint,
    TargetType, TimingWord, iter_effect_groups_full, meta_value,

)


from ._ti_matching import atom_matches_trigger, get_effect_value, get_trigger_probability, _get_listener_specificity_discount
from ._scope_match import _trigger_source_scope_matches

def _calc_ti(card, deck):
    """TI_score：C的效果产出触发D中其他卡的触发条件（spec §2.4.2 公式）

    TI_score = Σ trigger_value × trigger_prob × timing_modifier × discount
    遍历D中每张X（X≠C）的每个触发条件，检查C的原子效果是否能触发X的条件。
    使用 atom_matches_trigger、get_effect_value、get_trigger_probability、TI_TIMING_MODIFIER。
    """
    from probability_tables import TI_TIMING_MODIFIER

    score = 0.0
    for other in deck:
        if other.cname == card.cname:
            continue
        for _, full, x_atoms in iter_effect_groups_full(other, ROW_MAIN):
            # §2.4.3: AlternativeTrigger各子选项分别作为独立事件入口
            if get_trigger_decl(full).alternative_trigger:
                tc_names = [opt.trigger_condition for opt in get_trigger_decl(full).alternative_trigger.triggers]
            else:
                tc_name = get_trigger_condition(full).name if hasattr(get_trigger_condition(full), 'name') else ""
                tc_names = [tc_name]
            for tc_name in tc_names:
                if not tc_name:
                    continue
                # 跳过非触发类型条件（主动效果、永续效果、召唤规则等不被其他卡触发）
                # ON_SUMMON 是合法的被动触发——任何召唤行为都能触发→不应跳过
                # ON_ANY 也是合法触发——COUNTER_PLACE等通用事件→不应跳过
                if tc_name in {"IGNITION", "IGNITION_FROM_HAND", "IGNITION_FROM_PENDULUM_ZONE",
                               "PASSIVE", "PASSIVE_SUBSTITUTE", "PENDULUM_SCALE_PASSIVE",
                               "UNKNOWN", "INHERENT_SUMMON",  # 2026-08-13 迁移：删 SUMMON_RULE（已为声明原子）
                               "ON_ACTIVATION_CONDITIONAL",
                               "CONDITIONAL_IGNITION_FROM_HAND",
                               "CONDITIONAL_IGNITION_FROM_GY", "CONDITIONAL_IGNITION_FROM_HAND_GY",
                               "CONDITIONAL_IGNITION_FROM_BANISH",
                               "CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE"}:
                    continue
                # §5.2 listener_specificity: 计算 X 的监听泛用性折扣
                # 纯 ON_SUMMON/ON_SPECIAL_SUMMON 无 scope→×~0.35; 有 scope 约束→×0.55-0.85
                tc = None  # 原 getattr(m_x, 'trigger_constraint', None) 恒 None（EffectMeta 无公共字段）
                listener_discount = _get_listener_specificity_discount(tc_name, tc)
                for _, c_full, c_atoms in iter_effect_groups_full(card, ROW_MAIN):
                    for atom in c_atoms:
                        if not atom.type:
                            continue
                        is_match, discount = atom_matches_trigger(
                            atom.type,
                            tc_name,
                            atom_scopes=atom.scopes_groups,
                            trigger_scopes=get_trigger_decl(full).trigger_constraint,
                            destroyed_card_type=getattr(atom, 'destroyed_card_type', ''),
                            atom_source_locations=getattr(atom, 'source_locations', None)
                        )
                        if not is_match:
                            continue
                        # §2.4.2 TRIGGER_SOURCE_SCOPE: X的触发条件限定触发源scope→C须满足
                        if tc and getattr(tc, 'constraint_type', '') == 'TRIGGER_SOURCE_SCOPE' and tc.scope:
                            if not _trigger_source_scope_matches(card, tc.scope):
                                continue
                        # trigger_value = 该触发效果的ICP价值（spec：get_effect_value(X, matched_effect)）
                        trigger_value = get_effect_value(other, x_atoms)
                        # trigger_prob = 触发概率（基于C的效果性质）
                        trigger_prob = get_trigger_probability(atom.type, c_full)
                        # timing_modifier: 场合→1.0, 时→0.6
                        tw = meta_value(full, 'TIMING_WORD', TimingWord.IF).name
                        timing_mod = TI_TIMING_MODIFIER.get(tw, 0.8)
                        # spec公式: TI += trigger_value × trigger_prob × timing_mod × match_discount × listener_discount
                        score += trigger_value * trigger_prob * timing_mod * discount * listener_discount
    # 按卡组大小归一化：每张其他卡的平均 TI 贡献 × 10
    n_others = max(len(deck) - 1, 1)
    return min(score / n_others * 8.0, 15.0)
