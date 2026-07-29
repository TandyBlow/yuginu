"""split_trigger_detector.py — 把 parser/trigger_detector.py 切成 trigger_detector/ 包。

关键: @register_rule/@register_constraint 在导入时往模块级 _TRIGGER_RULES/_CONSTRAINT_RULES
注册。注册表+装饰器+dataclass+派发器(detect_trigger/trigger_constraint/detect_rule_declaration)
集中到 _registry.py; 各 rule 模块 from ._registry import register_rule; __init__.py bare-import
所有 rule/constraint 模块触发注册。优先级排序(_sorted_rules)保证注册顺序不影响结果。
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _slicer import write_package

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'scorer', 'parser', 'trigger_detector.py')
PKG = os.path.join(ROOT, 'scorer', 'parser', 'trigger_detector')

BASE = (
    "import re\n"
    "from typing import Optional, Callable\n"
    "from dataclasses import dataclass, field\n"
    "from model.card import (Card, CardType, MonsterType, SpellType, TrapType, Effect, "
    "TriggerCondition as TC, FrequencyRestriction, TimingWord, TargetType, "
    "TriggerConstraint, CompoundTrigger, AlternativeTrigger, TriggerOption, TriggerRelation, ScopeCondition)\n"
)

RR = ['from ._registry import register_rule, TriggerRule']
RC = ['from ._registry import register_constraint, ConstraintRule']

MODULES = {
    '_registry': (
        ['QUICK_EFFECT_PATTERNS', 'TriggerRule', '_TRIGGER_RULES', 'register_rule', '_sorted_rules',
         'ConstraintRule', '_CONSTRAINT_RULES', 'register_constraint',
         'detect_trigger', 'detect_rule_declaration', 'trigger_constraint', 'T'],
        []),
    'rules_passive_stat': (
        ['_rule_passive_meta_grant', '_rule_passive_implicit', '_rule_conditional_ns_mod',
         '_rule_passive_additional_normal_summon'], RR),
    'rules_passive_combat': (
        ['_rule_passive_piercing', '_rule_passive_destroy_on_attack',
         '_rule_passive_direct_attack', '_rule_passive_battle_damage_immunity'], RR),
    'rules_passive_material': (
        ['_rule_passive_material_grant', '_rule_passive_material_banish'], RR),
    'rules_passive_restrict': (
        ['_rule_passive_restrict', '_rule_conditional_self_destroy',
         '_rule_passive_conditional_action_restriction'], RR),
    'rules_cardtype': (
        ['_rule_ritual', '_rule_summon_rule', '_rule_use_restriction'], RR),
    'rules_passive_generic': (
        ['_rule_passive', '_rule_flip', '_rule_compound_phase'], RR),
    'rules_event_a': (
        ['_rule_handtrap', '_rule_opponent_activate_subtype', '_rule_self_ss_exact_name',
         '_rule_quick_both_turns', '_rule_field_archetype_limit', '_rule_name_on_field_limit',
         '_rule_summon_events', '_rule_ss_attempt', '_rule_auto_apply'], RR),
    'rules_leave_field': (
        ['_rule_leave_field_events'], RR),
    'rules_ignition': (
        ['_rule_position_change', '_rule_conditional_ignition', '_rule_dang_field_condition',
         '_rule_ignition_fallback', '_rule_ignition_from_hand', '_rule_added_to_hand',
         '_rule_spell_trap_default'], RR),
    'constraint_rules_a': (
        ['_crule_spell', '_crule_trap', '_crule_monster_eff', '_crule_ss_exact_one',
         '_crule_opponent_monster_ss', '_crule_summon_type', '_crule_lp',
         '_crule_specific_card', '_crule_gy_arch'], RC),
    'constraint_rules_b': (
        ['_crule_arch_destroy', '_KNOWN_RACES_BY_LEN', '_crule_source_scope',
         '_crule_not_self_activated', '_crule_turn', '_crule_chain_link'], RC),
    'constraint_rules_c': (
        ['_crule_self_pos', '_crule_battle', '_crule_field_cond', '_crule_field_stat_comp',
         '_crule_hand_empty', '_crule_banish_count', '_crule_deck_count'], RC),
    'effect_attributes': (
        ['spell_speed', 'timing_word', 'is_mandatory', 'is_quick_effect', 'targeting'],
        ['from ._registry import QUICK_EFFECT_PATTERNS']),
    'frequency': (['frequency'], []),
    'compound_trigger': (['classify_trigger_subject', '_restriction_duration_patterns', 'restriction_duration', 'build_compound_trigger'], []),
    'alternative_trigger': (['_resolve_alt_trigger_condition', 'build_alternative_trigger'], []),
    'effect_parsing': (['parse_effect_parts'], []),
}

INIT_REEXPORTS = {
    '_registry': ['detect_trigger', 'detect_rule_declaration', 'trigger_constraint',
                  'QUICK_EFFECT_PATTERNS', 'TriggerRule', 'ConstraintRule',
                  'register_rule', 'register_constraint'],
    'effect_attributes': ['spell_speed', 'timing_word', 'is_mandatory', 'is_quick_effect', 'targeting'],
    'frequency': ['frequency'],
    'compound_trigger': ['classify_trigger_subject', 'restriction_duration', 'build_compound_trigger'],
    'alternative_trigger': ['build_alternative_trigger'],
    'effect_parsing': ['parse_effect_parts'],
}

INIT_SIDE_EFFECTS = [
    'rules_passive_stat', 'rules_passive_combat', 'rules_passive_material', 'rules_passive_restrict',
    'rules_cardtype', 'rules_passive_generic', 'rules_event_a', 'rules_leave_field', 'rules_ignition',
    'constraint_rules_a', 'constraint_rules_b', 'constraint_rules_c',
]

if __name__ == '__main__':
    write_package(SRC, PKG, MODULES, BASE, INIT_REEXPORTS, INIT_SIDE_EFFECTS,
                  header_doc='由 trigger_detector.py 拆出')
