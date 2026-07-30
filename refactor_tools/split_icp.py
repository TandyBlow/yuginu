"""split_icp.py — 把 scoring/icp.py 切成 icp/ 包(阶段2, 手术后)。

surgery_icp.py 已把 calculate_effect_icp(496→32) 拆 6 helper, 全文件无 >200 函数。
本脚本做机械切片: 70 顶层块(65 函数 + 1 dataclass + 4 常量) → ~18 子模块, 均 <200。
配置必须覆盖全部块(_slicer.write_package 对未分配块 FATAL)。

分组按调用图簇 + 行号顺序。各模块 sibling import 按块内对 icp-内其他函数/
model.card / probability_tables / utils 的引用配(经 ast/通读核对)。
公开面 71 名全 re-export, 导入路径零变更。
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _slicer import write_package

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'scorer', 'scoring', 'icp.py')
PKG = os.path.join(ROOT, 'scorer', 'scoring', 'icp')

# 各子模块共享的基础 import(从原 icp.py 头部逐字搬)。模块按需精简由 slicer 不管,
# 这里给全量, 多余 import 不影响行为(Python 允许未用 import)。
BASE = (
    "import re\n"
    "from dataclasses import dataclass\n"
    "from typing import Dict, List, Optional, Set, Tuple\n\n"
    "from model.card import (\n"
    "    Card, CardType, MonsterType, Effect, TriggerCondition, TimingWord,\n"
    "    AtomEffect, CostAtom, FrequencyRestriction, ActivationSource,\n"
    "    ThresholdConvergeInfo,\n"
    "    ScopeCondition, MetaEffectType, Rider, BattlePosition, ThresholdSource, TargetOwner,\n"
    "    TargetType, RoleType,\n"
    "    NamedCardDependencyProfile,\n"
    ")\n"
    "from probability_tables import (\n"
    "    TIMING_WORD, SPELL_SPEED, SOURCE_LOCATION, QUALITY, TIMING_WINDOW,\n"
    "    FREQUENCY, PROACTIVE_TRIGGERS, DEFAULT_PROACTIVE_CORRECTION,\n"
    "    ATOM_BASE_VALUES, AND_COMPACT_PENALTY, TRIGGER_CONSTRAINT,\n"
    "    ICP_SCALE_FACTOR, ATK_NORM, DEF_NORM, LEVEL_NORMALIZATION,\n"
    "    STAT_EXPECT, EXPECTED_STATS_BY_LEVEL, SELF_LOCK_PENALTIES, DURATION_MODIFIERS, TIMING_MODIFIERS,\n"
    "    FIELD_STATE_CONSTRAINT_PENALTIES,\n"
    ")\n"
    "from utils import clamp, lookup_norm\n\n"
)

MODULES = {
    '_constants': (
        ['TRIGGER_SOURCE_SELF_EXCLUDED_MULTIPLIER',
         'TARGET_SCOPE_SELF_EXCLUDED_MULTIPLIER',
         'opponent_self_select_patterns',
         '_COST_EVENT_TO_COMMON_TRIGGERS'],
        []),  # 纯数据, 无依赖; 2 个死常量逐字保留(§3 不动死代码)
    '_factors': (
        ['compute_self_select_discount', 'diminishing_factor',
         'removal_diminishing_factor', '_marginal_factor_recover'],
        ['from ._constants import opponent_self_select_patterns']),
    '_body_stats': (
        ['adjust_ignore_summon_cond_bonus', 'dynamic_body_baseline',
         'normal_monster_icp_path', '_calculate_battle_stat_icp'],
        ['from ._factors import diminishing_factor, removal_diminishing_factor, _marginal_factor_recover',
         'from ._scope_match import _scope_condition_matches_card',
         'from ._shared_opt import _detect_stat_replacement']),
    # ===== calculate_effect_icp 手术产物 + 入口 =====
    '_effect_icp_mult': (
        ['_compute_effect_multipliers'],
        ['from ._factors import compute_self_select_discount, removal_diminishing_factor',
         'from ._constants import opponent_self_select_patterns',
         'from ._frequency import _aggregate_frequency',
         'from ._timing import _get_timing_window']),
    '_effect_icp_atoms': (
        ['_accumulate_conditional_group_icp', '_accumulate_atoms_icp'],
        ['from ._factors import removal_diminishing_factor, _marginal_factor_recover',
         'from ._body_stats import adjust_ignore_summon_cond_bonus',
         'from ._quality_cost import _calculate_quality, _calculate_source, _calculate_cost_penalty',
         'from ._post_destruct import _check_post_destruct_synergy']),
    '_effect_icp_post': (
        ['_accumulate_conditional_amplification_icp', '_accumulate_costs_icp',
         '_apply_effect_level_finalizers'],
        ['from ._quality_cost import _calculate_quality, _calculate_source, _calculate_cost_penalty']),
    '_effect_icp_core': (
        ['calculate_effect_icp'],
        ['from ._effect_icp_mult import _compute_effect_multipliers',
         'from ._effect_icp_atoms import _accumulate_conditional_group_icp, _accumulate_atoms_icp',
         'from ._effect_icp_post import (_accumulate_conditional_amplification_icp,'
         ' _accumulate_costs_icp, _apply_effect_level_finalizers)']),
    # ===== 频率 / timing / quality / cost =====
    '_frequency': (
        ['_aggregate_frequency', 'calculate_resource_bound', 'has_ss_self_atom',
         'is_grave_recovery_effect', 'check_physical_one_time',
         'aggregate_frequency_multiplier', '_detect_cost_as_effect'],
        ['from ._constants import _COST_EVENT_TO_COMMON_TRIGGERS']),
    '_timing': (
        ['_get_timing_window'], []),
    '_quality_cost': (
        ['_calculate_quality', '_calculate_source', '_calculate_cost_penalty',
         'estimate_db_delta_from_ss_upgrade', 'estimate_vul_improvement',
         'estimate_combat_value_gain'],
        []),
    # ===== 共享资源池 / 限制 / 自毁 =====
    '_shared_resource': (
        ['SharedResourcePool', 'detect_shared_resource_pools',
         '_shared_resource_penalty', 'apply_shared_resource_penalty'],
        []),
    '_restriction': (
        ['_use_restriction_penalty', '_resource_conversion_bonus',
         '_extract_costs_for_icp', '_post_success_self_destruct_cost',
         '_self_destruct_design_cost', '_cross_effect_constraint_penalty'],
        []),
    # ===== meta 效果值 / synergy =====
    '_meta_value': (
        ['calculate_meta_effect_value', 'effect_can_be_useful_in_opponent_turn',
         'calculate_reachability', '_persistence_factor'],
        ['from ._scope_match import _scope_condition_matches_card',
         'from ._effect_icp_core import calculate_effect_icp']),
    '_meta_synergy': (
        ['_calc_meta_effect_synergy', 'calculate_meta_effect_synergy',
         '_calc_meta_effect_synergy_non_passive_meta_grant', 'parse_meta_effect_grant',
         '_meta_effect_grant_bonus', 'scope_matches'],
        ['from ._meta_value import calculate_meta_effect_value, calculate_reachability, effect_can_be_useful_in_opponent_turn',
         'from ._scope_match import _scope_condition_matches_card']),
    # ===== scope 匹配(纯谓词) =====
    '_scope_match': (
        ['_scope_condition_matches_card', 'match_single_scope', 'matches', 'matches_group'],
        []),
    # ===== 共享 OPT / stat replacement / post-destruct =====
    '_shared_opt': (
        ['detect_shared_opt_effects', 'extract_affected_effect_numbers',
         'extract_affected_numbers_from_freq_text', '_shared_opt_adjustment',
         '_detect_stat_replacement'],
        []),
    '_post_destruct': (
        ['_check_post_destruct_synergy'], []),
    # ===== named-card 依赖族 =====
    '_named_util': (
        ['extract_exact_names', 'compute_base_ICP', 'infer_required_location'],
        []),
    '_named_dependency': (
        ['named_card_dependency_score'],
        ['from ._named_util import extract_exact_names, compute_base_ICP, infer_required_location',
         'from ._effect_icp_core import calculate_effect_icp']),
    '_named_scope': (
        ['scope_driven_named_card_requirement', 'named_card_cost_dependency',
         'recompute_deckbuilding_availability_from_deck',
         'recompute_gameplay_availability_for_named_costs'],
        ['from ._named_util import extract_exact_names']),
    # ===== synergy 链 / cost-as-effect / self-lock =====
    '_synergy_bonuses': (
        ['_self_enabling_chain_bonus', '_cost_reuse_bonus'], []),
    '_cost_as_effect': (
        ['apply_cost_as_effect_modifications'],
        ['from ._frequency import _detect_cost_as_effect']),
    '_self_lock': (
        ['calculate_self_lock_penalty'], []),
    # ===== 顶层入口 =====
    '_core': (
        ['calculate_icp'],
        ['from ._effect_icp_core import calculate_effect_icp',
         'from ._body_stats import _calculate_battle_stat_icp',
         'from ._frequency import _aggregate_frequency, aggregate_frequency_multiplier, _detect_cost_as_effect',
         'from ._shared_resource import (_shared_resource_penalty, apply_shared_resource_penalty,'
         ' detect_shared_resource_pools)',
         'from ._restriction import (_use_restriction_penalty, _resource_conversion_bonus,'
         ' _extract_costs_for_icp, _post_success_self_destruct_cost, _self_destruct_design_cost,'
         ' _cross_effect_constraint_penalty)',
         'from ._meta_synergy import _meta_effect_grant_bonus, _calc_meta_effect_synergy',
         'from ._shared_opt import _shared_opt_adjustment',
         'from ._synergy_bonuses import _self_enabling_chain_bonus, _cost_reuse_bonus',
         'from ._body_stats import adjust_ignore_summon_cond_bonus',
         'from ._self_lock import calculate_self_lock_penalty',
         'from ._named_scope import scope_driven_named_card_requirement']),
    '_raw': (
        ['get_effect_icp_raw'],
        ['from ._effect_icp_core import calculate_effect_icp']),
}

# __init__ re-export 全 71 公开名(含外部 8 处 import 站点用到的全部)。
INIT_REEXPORTS = {
    '_constants': ['TRIGGER_SOURCE_SELF_EXCLUDED_MULTIPLIER',
                   'TARGET_SCOPE_SELF_EXCLUDED_MULTIPLIER',
                   'opponent_self_select_patterns',
                   '_COST_EVENT_TO_COMMON_TRIGGERS'],
    '_factors': ['compute_self_select_discount', 'diminishing_factor',
                 'removal_diminishing_factor', '_marginal_factor_recover'],
    '_body_stats': ['adjust_ignore_summon_cond_bonus', 'dynamic_body_baseline',
                    'normal_monster_icp_path', '_calculate_battle_stat_icp'],
    '_effect_icp_core': ['calculate_effect_icp'],
    '_frequency': ['_aggregate_frequency', 'calculate_resource_bound', 'has_ss_self_atom',
                   'is_grave_recovery_effect', 'check_physical_one_time',
                   'aggregate_frequency_multiplier', '_detect_cost_as_effect'],
    '_timing': ['_get_timing_window'],
    '_quality_cost': ['_calculate_quality', '_calculate_source', '_calculate_cost_penalty',
                      'estimate_db_delta_from_ss_upgrade', 'estimate_vul_improvement',
                      'estimate_combat_value_gain'],
    '_shared_resource': ['SharedResourcePool', 'detect_shared_resource_pools',
                         '_shared_resource_penalty', 'apply_shared_resource_penalty'],
    '_restriction': ['_use_restriction_penalty', '_resource_conversion_bonus',
                     '_extract_costs_for_icp', '_post_success_self_destruct_cost',
                     '_self_destruct_design_cost', '_cross_effect_constraint_penalty'],
    '_meta_value': ['calculate_meta_effect_value', 'effect_can_be_useful_in_opponent_turn',
                    'calculate_reachability', '_persistence_factor'],
    '_meta_synergy': ['_calc_meta_effect_synergy', 'calculate_meta_effect_synergy',
                      '_calc_meta_effect_synergy_non_passive_meta_grant', 'parse_meta_effect_grant',
                      '_meta_effect_grant_bonus', 'scope_matches'],
    '_scope_match': ['_scope_condition_matches_card', 'match_single_scope', 'matches', 'matches_group'],
    '_shared_opt': ['detect_shared_opt_effects', 'extract_affected_effect_numbers',
                    'extract_affected_numbers_from_freq_text', '_shared_opt_adjustment',
                    '_detect_stat_replacement'],
    '_post_destruct': ['_check_post_destruct_synergy'],
    '_named_util': ['extract_exact_names', 'compute_base_ICP', 'infer_required_location'],
    '_named_dependency': ['named_card_dependency_score'],
    '_named_scope': ['scope_driven_named_card_requirement', 'named_card_cost_dependency',
                     'recompute_deckbuilding_availability_from_deck',
                     'recompute_gameplay_availability_for_named_costs'],
    '_synergy_bonuses': ['_self_enabling_chain_bonus', '_cost_reuse_bonus'],
    '_cost_as_effect': ['apply_cost_as_effect_modifications'],
    '_self_lock': ['calculate_self_lock_penalty'],
    '_core': ['calculate_icp'],
    '_raw': ['get_effect_icp_raw'],
}

if __name__ == '__main__':
    write_package(SRC, PKG, MODULES, BASE, INIT_REEXPORTS,
                  header_doc='由 icp.py 拆出(含 calculate_effect_icp 手术产物)')