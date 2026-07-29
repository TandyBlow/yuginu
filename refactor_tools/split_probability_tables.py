"""split_probability_tables.py — 把 scorer/probability_tables.py 切成 probability_tables/ 包。

纯结构拆分(逐字搬运)。该模块被全项目 import, __init__.py 必须逐字重导出全部公开常量/函数,
外加两行后向兼容的 from-import (expected_uses_per_turn/resolve_unknown_atk 来自 utils,
REGEX_ZH/EN/JP/get_regex 来自 parser.regex_library)——这两行原文件作为顶级副作用 import
存在(L419/L425),parse_blocks 不捕获它们, 故手动放进 __init__。

子模块按职责切分(均为纯 DATA 表 + 少量 estimate_* 函数):
  weights / timing / frequency_quality / opponent_estimates / atom_values /
  lock_penalties / stat_norm / ti_trigger / pendulum / threshold_estimates /
  link_probability / trigger_subject_location / state_material_estimates /
  constraint_misc / compat

跨模块调用: 全部 estimate_* 与其依赖表同模块, 无 sibling import 需求。
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _slicer import write_package

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'scorer', 'probability_tables.py')
PKG = os.path.join(ROOT, 'scorer', 'probability_tables')

# 源文件顶部真实 import 块 (逐字), 放进每个子模块
BASE = (
    "from registry.atom_catalog import ATOM_BASE_VALUES as _CATALOG_BASE_VALUES, ATOM_CATALOG\n"
    "from utils import clamp, lookup_norm, estimate_variable_cost as _estimate_variable_cost\n"
    "from model.card import CardType, MonsterType\n"
)

MODULES = {
    'weights': (
        ['WEIGHTS_WITH_OPPONENT', 'WEIGHTS_WITHOUT_OPPONENT', 'ICP_SCALE_FACTOR'],
        []),
    'timing': (
        ['TIMING_WORD', 'get_timing_word_multiplier', 'TIMING_WINDOW', 'PHASE_SURVIVAL'],
        []),
    'frequency_quality': (
        ['SPELL_SPEED', 'QUALITY', 'AND_COMPACT_PENALTY', 'FREQUENCY',
         'SOURCE_LOCATION', 'OPPONENT_ZONE_PREFERENCE'],
        []),
    'opponent_estimates': (
        ['OPPONENT_REMOVAL_EXPECTED_TURN', 'MONSTER_NATURAL_SURVIVAL', 'LEAVE_FIELD_PROB',
         'OPPONENT_ATK_ESTIMATES', 'OPPONENT_DEF_ESTIMATE', 'ZONE_OCCUPANCY_PROBS'],
        []),
    'atom_values': (
        ['ATOM_BASE_VALUES'],
        []),
    'lock_penalties': (
        ['SELF_LOCK_PENALTIES', 'FIELD_STATE_CONSTRAINT_PENALTIES', 'DURATION_MODIFIERS',
         'DURATION_PENALTY_MODIFIERS', 'TIMING_MODIFIERS'],
        []),
    'stat_norm': (
        ['ATK_NORM', 'DEF_NORM', 'LEVEL_NORMALIZATION', 'LEVEL_NORM',
         'STAT_EXPECT', 'EXPECTED_STATS_BY_LEVEL'],
        []),
    'ti_trigger': (
        ['TI_TRIGGER_PROBABILITY', 'TI_PRECISION_DISCOUNT', 'TI_TIMING_MODIFIER',
         'PROACTIVE_TRIGGERS', 'DEFAULT_PROACTIVE_CORRECTION', 'GENERIC_GY_THREAT_LEVELS'],
        []),
    'pendulum': (
        ['PENDULUM_PLACEMENT_ISD', 'PENDULUM_MATCHUP_FACTOR_BASE',
         'PENDULUM_S_T_REMOVAL_FACTOR', 'PENDULUM_GENERIC_REMOVAL_FACTOR',
         'PENDULUM_MAX_G_DRAW_PENALTY'],
        []),
    'threshold_estimates': (
        ['_STAT_FUNC_TO_TYPE', 'estimate_tributes_for_threshold',
         'LP_DAMAGE_THRESHOLDS', 'RETURN_TO_DECK_POSITION_MODIFIERS'],
        []),
    'link_probability': (
        ['_count_link_monsters_in_D', '_estimate_ex_zone_occupancy', 'DIAGONAL_ARROWS',
         'estimate_linked_probability', 'estimate_mutual_linked_probability',
         'estimate_P_linked', 'estimate_P_mutual_linked', 'estimate_P_extra_linked'],
        []),
    'trigger_subject_location': (
        ['TRIGGER_SUBJECT_TIMING_MODIFIERS', 'TRIGGER_SUBJECT_SURPRISE_PREMIUM',
         'DEFAULT_LOCATION_PROBS', 'NAMED_CARD_LOCATION_PROB',
         'SUMMON_ORIGIN_FIELD_PRESENCE'],
        []),
    'state_material_estimates': (
        ['estimate_P_state', 'estimate_P_material'],
        []),
    'constraint_misc': (
        ['TRIGGER_CONSTRAINT', 'ZERO_SELF_RESTRICTION_THRESHOLD', 'DEFAULT_HANDTRAP_RATE',
         'DEFAULT_BOARD_BREAKER_RATE', 'MONSTER_AVERAGE_FIELD_TURNS', 'AVERAGE_DUEL_TURNS'],
        []),
    'compat': (
        ['estimate_variable_cost'],
        []),
}

# __init__.py 重导出全部公开名(常量表+函数)。带下划线前缀的私有 helper 不重导出
# (_count_link_monsters_in_D / _estimate_ex_zone_occupancy / _STAT_FUNC_TO_TYPE / _CATALOG_BASE_VALUES)。
INIT_REEXPORTS = {
    'weights': ['WEIGHTS_WITH_OPPONENT', 'WEIGHTS_WITHOUT_OPPONENT', 'ICP_SCALE_FACTOR'],
    'timing': ['TIMING_WORD', 'get_timing_word_multiplier', 'TIMING_WINDOW', 'PHASE_SURVIVAL'],
    'frequency_quality': ['SPELL_SPEED', 'QUALITY', 'AND_COMPACT_PENALTY', 'FREQUENCY',
                          'SOURCE_LOCATION', 'OPPONENT_ZONE_PREFERENCE'],
    'opponent_estimates': ['OPPONENT_REMOVAL_EXPECTED_TURN', 'MONSTER_NATURAL_SURVIVAL',
                           'LEAVE_FIELD_PROB', 'OPPONENT_ATK_ESTIMATES', 'OPPONENT_DEF_ESTIMATE',
                           'ZONE_OCCUPANCY_PROBS'],
    'atom_values': ['ATOM_BASE_VALUES'],
    'lock_penalties': ['SELF_LOCK_PENALTIES', 'FIELD_STATE_CONSTRAINT_PENALTIES',
                       'DURATION_MODIFIERS', 'DURATION_PENALTY_MODIFIERS', 'TIMING_MODIFIERS'],
    'stat_norm': ['ATK_NORM', 'DEF_NORM', 'LEVEL_NORMALIZATION', 'LEVEL_NORM',
                  'STAT_EXPECT', 'EXPECTED_STATS_BY_LEVEL'],
    'ti_trigger': ['TI_TRIGGER_PROBABILITY', 'TI_PRECISION_DISCOUNT', 'TI_TIMING_MODIFIER',
                   'PROACTIVE_TRIGGERS', 'DEFAULT_PROACTIVE_CORRECTION', 'GENERIC_GY_THREAT_LEVELS'],
    'pendulum': ['PENDULUM_PLACEMENT_ISD', 'PENDULUM_MATCHUP_FACTOR_BASE',
                 'PENDULUM_S_T_REMOVAL_FACTOR', 'PENDULUM_GENERIC_REMOVAL_FACTOR',
                 'PENDULUM_MAX_G_DRAW_PENALTY'],
    'threshold_estimates': ['estimate_tributes_for_threshold', 'LP_DAMAGE_THRESHOLDS',
                            'RETURN_TO_DECK_POSITION_MODIFIERS'],
    'link_probability': ['estimate_linked_probability', 'estimate_mutual_linked_probability',
                         'estimate_P_linked', 'estimate_P_mutual_linked', 'estimate_P_extra_linked',
                         'DIAGONAL_ARROWS'],
    'trigger_subject_location': ['TRIGGER_SUBJECT_TIMING_MODIFIERS', 'TRIGGER_SUBJECT_SURPRISE_PREMIUM',
                                 'DEFAULT_LOCATION_PROBS', 'NAMED_CARD_LOCATION_PROB',
                                 'SUMMON_ORIGIN_FIELD_PRESENCE'],
    'state_material_estimates': ['estimate_P_state', 'estimate_P_material'],
    'constraint_misc': ['TRIGGER_CONSTRAINT', 'ZERO_SELF_RESTRICTION_THRESHOLD',
                        'DEFAULT_HANDTRAP_RATE', 'DEFAULT_BOARD_BREAKER_RATE',
                        'MONSTER_AVERAGE_FIELD_TURNS', 'AVERAGE_DUEL_TURNS'],
    'compat': ['estimate_variable_cost'],
}


if __name__ == '__main__':
    write_package(SRC, PKG, MODULES, BASE, INIT_REEXPORTS,
                  init_side_effect_imports=(),
                  header_doc='由 probability_tables.py 拆出(逐字)')

    # 后向兼容: 原文件 L419/L425 两行顶级 from-import 作为副作用重导出, parse_blocks 不捕获,
    # 手动追加到 __init__.py 末尾, 保持 "from probability_tables import expected_uses_per_turn / REGEX_ZH" 可用。
    init_path = os.path.join(PKG, '__init__.py')
    with open(init_path, 'a', encoding='utf-8') as f:
        f.write('\n# 后向兼容: 从 utils / parser.regex_library 重导出 (原文件 L419/L425)\n')
        f.write('from utils import expected_uses_per_turn, resolve_unknown_atk  # noqa: F401\n')
        f.write('from parser.regex_library import REGEX_ZH, REGEX_EN, REGEX_JP, get_regex  # noqa: F401\n')
    print("APPENDED: 2 backward-compat re-import lines to __init__.py")
