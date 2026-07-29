"""split_eff.py — 把 scorer/scoring/eff.py 切成 eff/ 包。

单一职责拆分（纯结构搬运，逐字不动）：
  _common           通用计数工具
  _delay            延迟收益折现
  _cost_availability 成本可实现性 (P52-FIX-5)
  _summon_rule      SUMMON_RULE 成本 (P50-FIX-4)
  _retention        手卡/祭品留存成本 (P17/P37)
  _stat_costs       stat 机会成本 + 额外卡组卡位 (P40-2/P22)
  _efficiency       主函数 calculate_efficiency + _calculate_icp_raw (聚合所有 helper)
  _quality          同等级 ATK/DEF 偏差 quality 修正 (补充5)

calculate_efficiency 调用大量跨模块 helper，故 _efficiency 持有全部 sibling import。
公开面保持不变：from scoring.eff import <name> 仍可用。
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _slicer import write_package

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'scorer', 'scoring', 'eff.py')
PKG = os.path.join(ROOT, 'scorer', 'scoring', 'eff')

BASE = (
    "import re\n"
    "from typing import Optional\n"
    "\n"
    "from model.card import Card, CardType, MonsterType, TrapType, TriggerCondition\n"
    "from utils import clamp, converge_factor_for_threshold\n"
    "from probability_tables import STAT_EXPECT\n"
)

# _cost_availability 调用 _common 的 count_cards_by_continuous_st
COST_AVAIL_SIB = ['from ._common import count_cards_by_type, count_cards_by_continuous_st']

# _efficiency 是主聚合点：调用 helper 跨越多模块
EFF_SIB = [
    'from ._delay import _calculate_delay_discount',
    'from ._cost_availability import calculate_conditional_cost_penalty',
    'from ._summon_rule import calculate_summon_rule_cost',
    'from ._retention import (_calculate_tribute_cost, _calculate_trap_retention_cost, '
    '_calculate_monster_hand_retention_cost)',
    'from ._stat_costs import calculate_stat_opportunity_cost, calculate_extra_deck_slot_cost',
]

MODULES = {
    '_common': (
        ['count_cards_by_type', 'count_cards_by_continuous_st'],
        [],
    ),
    '_delay': (
        ['_calculate_delay_discount'],
        [],
    ),
    '_cost_availability': (
        ['estimate_scope_field_availability', 'estimate_cost_availability',
         'calculate_conditional_cost_penalty'],
        COST_AVAIL_SIB,
    ),
    '_summon_rule': (
        ['extract_summon_rule_text', 'calculate_summon_rule_cost'],
        [],
    ),
    '_retention': (
        ['_calculate_tribute_cost', '_calculate_trap_retention_cost',
         '_calculate_monster_hand_retention_cost'],
        [],
    ),
    '_stat_costs': (
        ['calculate_stat_opportunity_cost', 'calculate_extra_deck_slot_cost'],
        [],
    ),
    '_efficiency': (
        ['calculate_efficiency', '_calculate_icp_raw'],
        EFF_SIB,
    ),
    '_quality': (
        ['calculate_quality_multiplier'],
        [],
    ),
}

# 公开面：所有非下划线公开函数 + 历史被 import 的 helper，保持向后兼容
INIT_REEXPORTS = {
    '_common': ['count_cards_by_type', 'count_cards_by_continuous_st'],
    '_cost_availability': ['estimate_scope_field_availability', 'estimate_cost_availability',
                           'calculate_conditional_cost_penalty'],
    '_summon_rule': ['extract_summon_rule_text', 'calculate_summon_rule_cost'],
    '_stat_costs': ['calculate_stat_opportunity_cost', 'calculate_extra_deck_slot_cost'],
    '_efficiency': ['calculate_efficiency', '_calculate_icp_raw'],
    '_quality': ['calculate_quality_multiplier'],
}

if __name__ == '__main__':
    write_package(SRC, PKG, MODULES, BASE, INIT_REEXPORTS, (),
                  header_doc='由 scoring/eff.py 拆出')
