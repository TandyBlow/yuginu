"""split_syn.py — 把 scoring/syn.py(3628行, 83块) 切成 syn/ 包(手术后)。

surgery 已把 classify_roles_full/_calc_role_score/_calc_trait_synergy 拆细, 全块 <200。
分组按主题 + 调用图簇。每模块 <200 行。公开面全 re-export, 导入路径零变更。
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _slicer import write_package

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'scorer', 'scoring', 'syn.py')
PKG = os.path.join(ROOT, 'scorer', 'scoring', 'syn')

# 全量外部 import 头(各模块按需, autoflake 清余)。懒导入(function内)留在体内不动。
BASE = (
    "import re\n"
    "from typing import Dict, List, Optional, Set, Tuple\n\n"
    "from model.card import (\n"
    "    Card, CardType, MonsterType, Effect, TriggerCondition, AtomEffect,\n"
    "    CostAtom, CostEvent, ScopeCondition, TriggerConstraint,\n"
    "    TargetType, TimingWord,\n"
    ")\n"
    "from utils import clamp\n\n"
)

# 模块配置: {modname: ([块名...], [sibling import 行...])}
MODULES = {
    # ── 常量/数据(纯引用, 无 sibling 依赖) ──
    '_constants': (
        ['_CORE_ROLES', '_OTHER_ROLE_SCORES', '_ATOM_TO_TRIGGER_MAP'],
        []),

    # ── 角色分类(3 手术产物) ──
    '_roles_core': (
        ['classify_roles_full', '_classify_core_roles'],
        ['from ._roles_aux import _classify_aux_roles',
         'from ._roles_material import _classify_material_roles']),
    '_roles_aux': (
        ['_classify_aux_roles'],
        []),
    '_roles_material': (
        ['_classify_material_roles'],
        []),

    # ── scope/trigger 条件匹配(纯谓词, 被 TI/TO 复用) ──
    '_scope_match': (
        ['_atom_produces_event', '_scope_matches', '_scope_condition_matches_card',
         '_trigger_source_scope_matches', '_card_in_atom_scope', '_get_atom_scope_specificity'],
        []),

    # ── TI/TO/NS 三项核心计算 ──
    '_ti': (
        ['_calc_ti'],
        ['from ._ti_matching import atom_matches_trigger, get_effect_value, get_trigger_probability',
         'from ._scope_match import _trigger_source_scope_matches']),
    '_to': (
        ['_calc_to'],
        ['from ._scope_match import _atom_produces_event, _card_in_atom_scope, _get_atom_scope_specificity']),
    '_ns': (
        ['_calc_ns'],
        []),

    # ── 角色计数/质量评估 ──
    '_role_counts': (
        ['_count_cards_with_role', 'count_cards_with_role',
         'count_synchro_in_D', 'count_cards_triggered_by_mill'],
        ['from ._roles_core import classify_roles_full']),
    '_role_quality': (
        ['_assess_searcher_quality', '_assess_endboard_quality',
         '_assess_breaker_quality', '_assess_generic_role_quality',
         '_has_self_constraint_trigger'],
        []),

    # ── role_score 计算(手术拆为 10+ helper) ──
    '_role_score_core': (
        ['_calc_role_score', '_covers_other_monsters', '_score_core_roles'],
        ['from ._roles_core import classify_roles_full',
         'from ._role_counts import _count_cards_with_role',
         'from ._role_quality import _assess_generic_role_quality',
         'from ._role_score_r9 import _score_r9_r12, _score_r13_r16',
         'from ._role_score_extra import _score_generic_material_fodder,'
         ' _score_sacrifice_outlet, _apply_flat_other_roles',
         'from ._role_score_bonus import _calc_soft_endboard_bonus,'
         ' _calc_passive_lock_bonus, _calc_event_summon_bonus, _calc_endboard_coverage',
         'from ._role_score_fusion import _score_fusion_payout, _score_link_climber',
         'from ._role_score_tribute import _score_tribute_fodder']),
    '_role_score_r9': (
        ['_score_r9_r12', '_score_r13_r16'],
        ['from ._role_counts import _count_cards_with_role, count_synchro_in_D, count_cards_triggered_by_mill',
         'from ._deck_strategy import classify_deck_strategy']),
    '_role_score_extra': (
        ['_score_generic_material_fodder', '_score_sacrifice_outlet', '_apply_flat_other_roles'],
        ['from ._constants import _CORE_ROLES, _OTHER_ROLE_SCORES',
         'from ._role_counts import _count_cards_with_role',
         'from ._deck_strategy import classify_deck_strategy',
         'from ._synergy_asymmetry import count_cards_in_D_needing_combo',
         'from ._cost_ti_score import calculate_cost_ti_score']),
    '_role_score_bonus': (
        ['_calc_soft_endboard_bonus', '_calc_passive_lock_bonus',
         '_calc_event_summon_bonus', '_calc_endboard_coverage'],
        ['from ._constants import _OTHER_ROLE_SCORES',
         'from ._role_score_core import _covers_other_monsters']),
    '_role_score_fusion': (
        ['_score_fusion_payout', '_score_link_climber'],
        ['from ._constants import _CORE_ROLES, _OTHER_ROLE_SCORES',
         'from ._role_counts import _count_cards_with_role',
         'from ._role_quality import _has_self_constraint_trigger',
         'from ._deck_strategy import classify_deck_strategy']),
    '_role_score_tribute': (
        ['_score_tribute_fodder'],
        ['from ._constants import _OTHER_ROLE_SCORES',
         'from ._role_counts import _count_cards_with_role']),

    # ── trait_synergy(手术拆 8 helper) ──
    '_trait_core': (
        ['_calc_trait_synergy', '_extract_delta_level', '_trait_overlap_core'],
        ['from ._trait_bonus import _trait_archetype_synergy_bonus, _trait_apply_scarcity_bonus, _trait_apply_ability_tag_penalty',
         'from ._trait_penalty import _trait_apply_field_cycle_penalty, _trait_apply_lone_attacker_discount',
         'from ._trait_reference import _trait_named_reference_synergy']),
    '_trait_bonus': (
        ['_trait_archetype_synergy_bonus', '_trait_apply_scarcity_bonus',
         '_trait_apply_ability_tag_penalty'],
        ['from ._synergy_asymmetry import count_cards_in_D_needing_combo, calc_ability_tag_contradiction_penalty']),
    '_trait_penalty': (
        ['_trait_apply_field_cycle_penalty', '_trait_apply_lone_attacker_discount'],
        []),
    '_trait_reference': (
        ['_trait_named_reference_synergy', '_populate_reference_graph_edges'],
        []),

    # ── P51 因果角色 / 不对称修正 ──
    '_causal_role': (
        ['detect_causal_role', 'estimate_dependency_severity',
         'estimate_supporter_scope', 'estimate_condition_satisfaction'],
        []),
    '_synergy_asymmetry': (
        ['calculate_synergy_asymmetry', 'calc_ability_tag_contradiction_penalty',
         'count_cards_in_D_needing_combo'],
        ['from ._causal_role import detect_causal_role, estimate_dependency_severity,'
         ' estimate_supporter_scope, estimate_condition_satisfaction']),

    # ── cost 协同 / bridge / 灵摆 ──
    '_cost_synergy': (
        ['_populate_cost_synergy_rebate', '_calc_cost_synergy_bonus',
         'calculate_cost_synergy_bonus', '_calc_pendulum_scale_synergy'],
        ['from ._ti_matching import get_effect_raw_value',
         'from ._cost_ti_bridge import cost_matches_trigger',
         'from ._cost_ti_util import calculate_active_utilization_synergy']),

    # ── 卡组策略 ──
    '_deck_density': (
        ['_compute_density_metrics'],
        []),
    '_deck_strategy': (
        ['classify_deck_strategy'],
        ['from ._deck_density import _compute_density_metrics']),

    # ── TI 原子匹配(核心表+匹配函数) ──
    '_ti_matching': (
        ['atom_matches_trigger', 'get_effect_value', 'get_trigger_probability',
         'get_effect_raw_value', 'scope_matches_card'],
        ['from ._constants import _ATOM_TO_TRIGGER_MAP']),

    # ── cost→TI 桥接 ──
    '_cost_ti_bridge': (
        ['cost_matches_trigger', 'trigger_matches_cost_event',
         'violates_cost_event_constraint'],
        ['from ._ti_matching import scope_matches_card']),
    '_cost_ti_locations': (
        ['get_scope_locations', 'get_cost_target_location',
         'extract_target_card_info_from_cost', 'effect_uses_location_as_source',
         'scope_matches_target_card'],
        []),
    '_cost_ti_util': (
        ['estimate_expected_targets', 'calculate_reachability_for_target',
         'calculate_active_utilization_synergy'],
        ['from ._cost_ti_locations import get_cost_target_location,'
         ' extract_target_card_info_from_cost, effect_uses_location_as_source,'
         ' scope_matches_target_card, get_scope_locations',
         'from ._ti_matching import get_effect_value']),
    '_cost_ti_score': (
        ['get_cost_ti_events', 'calculate_cost_ti_score'],
        ['from ._cost_ti_bridge import trigger_matches_cost_event,'
         ' violates_cost_event_constraint',
         'from ._ti_matching import get_effect_value, get_trigger_probability']),

    # ── 顶层编排 ──
    '_orchestrator': (
        ['calculate_syn', '_sigmoid_scale'],
        ['from ._ti import _calc_ti',
         'from ._to import _calc_to',
         'from ._ns import _calc_ns',
         'from ._role_score_core import _calc_role_score',
         'from ._trait_core import _calc_trait_synergy',
         'from ._synergy_asymmetry import calculate_synergy_asymmetry',
         'from ._cost_synergy import _calc_cost_synergy_bonus, _calc_pendulum_scale_synergy']),
}

# __init__ re-export 全部公开名(外部 import 站点用到 + 框架 doc 引用到的全部)
INIT_REEXPORTS = {
    '_constants': ['_CORE_ROLES', '_OTHER_ROLE_SCORES', '_ATOM_TO_TRIGGER_MAP'],
    '_roles_core': ['classify_roles_full', '_classify_core_roles'],
    '_roles_aux': ['_classify_aux_roles'],
    '_roles_material': ['_classify_material_roles'],
    '_scope_match': ['_scope_matches', '_scope_condition_matches_card',
                     '_trigger_source_scope_matches', '_card_in_atom_scope',
                     '_get_atom_scope_specificity', '_atom_produces_event'],
    '_ti': ['_calc_ti'],
    '_to': ['_calc_to'],
    '_ns': ['_calc_ns'],
    '_role_counts': ['_count_cards_with_role', 'count_cards_with_role',
                     'count_synchro_in_D', 'count_cards_triggered_by_mill'],
    '_role_quality': ['_assess_searcher_quality', '_assess_endboard_quality',
                      '_assess_breaker_quality', '_assess_generic_role_quality',
                      '_has_self_constraint_trigger'],
    '_role_score_core': ['_calc_role_score', '_covers_other_monsters', '_score_core_roles'],
    '_role_score_r9': ['_score_r9_r12', '_score_r13_r16'],
    '_role_score_extra': ['_score_generic_material_fodder', '_score_sacrifice_outlet',
                          '_apply_flat_other_roles'],
    '_role_score_bonus': ['_calc_soft_endboard_bonus', '_calc_passive_lock_bonus',
                          '_calc_event_summon_bonus', '_calc_endboard_coverage'],
    '_role_score_fusion': ['_score_fusion_payout', '_score_link_climber'],
    '_role_score_tribute': ['_score_tribute_fodder'],
    '_trait_core': ['_calc_trait_synergy', '_extract_delta_level', '_trait_overlap_core'],
    '_trait_bonus': ['_trait_archetype_synergy_bonus', '_trait_apply_scarcity_bonus',
                     '_trait_apply_ability_tag_penalty'],
    '_trait_penalty': ['_trait_apply_field_cycle_penalty', '_trait_apply_lone_attacker_discount'],
    '_trait_reference': ['_trait_named_reference_synergy', '_populate_reference_graph_edges'],
    '_causal_role': ['detect_causal_role', 'estimate_dependency_severity',
                     'estimate_supporter_scope', 'estimate_condition_satisfaction'],
    '_synergy_asymmetry': ['calculate_synergy_asymmetry',
                           'calc_ability_tag_contradiction_penalty',
                           'count_cards_in_D_needing_combo'],
    '_cost_synergy': ['_populate_cost_synergy_rebate', '_calc_cost_synergy_bonus',
                      'calculate_cost_synergy_bonus', '_calc_pendulum_scale_synergy'],
    '_deck_density': ['_compute_density_metrics'],
    '_deck_strategy': ['classify_deck_strategy'],
    '_ti_matching': ['atom_matches_trigger', 'get_effect_value', 'get_trigger_probability',
                     'get_effect_raw_value', 'scope_matches_card'],
    '_cost_ti_bridge': ['cost_matches_trigger', 'trigger_matches_cost_event',
                        'violates_cost_event_constraint'],
    '_cost_ti_locations': ['get_scope_locations', 'get_cost_target_location',
                           'extract_target_card_info_from_cost',
                           'effect_uses_location_as_source', 'scope_matches_target_card'],
    '_cost_ti_util': ['estimate_expected_targets', 'calculate_reachability_for_target',
                      'calculate_active_utilization_synergy'],
    '_cost_ti_score': ['get_cost_ti_events', 'calculate_cost_ti_score'],
    '_orchestrator': ['calculate_syn', '_sigmoid_scale'],
}

if __name__ == '__main__':
    write_package(SRC, PKG, MODULES, BASE, INIT_REEXPORTS,
                  header_doc='由 syn.py 拆出(含 3 巨函数手术产物)')
