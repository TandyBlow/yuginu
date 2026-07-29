"""split_cost_extractor.py — 把 parser/cost_extractor.py 切成 cost_extractor/ 包。

函数手术(阶段1, surgery_cost_extractor.py 已做)后: extract_costs 从 345 行降到 ~172
(抽 _extract_threshold_costs/_extract_material_costs/_postprocess_costs 三个独立纯函数)。
本脚本做阶段2 机械切片, 14 顶层块 → 6 子模块, 均 <200:
- _core.py:      extract_costs(唯一公开面入口)
- _tables.py:    DEFAULT_AVAILABILITY_FACTORS(dead 数据表, 仍 re-export 保持公开面)
- _events.py:    _build_cost_events
- _estimates.py: _cost_avail/_rarity_penalty/_estimate_tributes_for_threshold/_STAT_FUNC_TO_TYPE/_TYPE_TO_STAT_FUNC
- _scope.py:     _populate_cost_scope_constraints/_recompute_availability_from_scope/_populate_availability_layers/_postprocess_costs
- _extract.py:   _extract_threshold_costs/_extract_material_costs
依赖无环: _core→{_estimates,_extract,_scope}, _scope→_events, _extract→_estimates。
公开面零变更: text_parser 的 `from parser.cost_extractor import extract_costs` 继续生效。
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _slicer import write_package

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'scorer', 'parser', 'cost_extractor.py')
PKG = os.path.join(ROOT, 'scorer', 'parser', 'cost_extractor')

BASE = ""  # 无全局 import; 各模块 siblings 按需

MODULES = {
    '_core': (
        ['extract_costs'],
        ['import re',
         'from model.card import CostAtom, ScopeCondition',
         'from ._estimates import _cost_avail, _rarity_penalty',
         'from ._extract import _extract_threshold_costs, _extract_material_costs',
         'from ._scope import _postprocess_costs']),
    '_tables': (
        ['DEFAULT_AVAILABILITY_FACTORS'],
        []),
    '_events': (
        ['_build_cost_events'],
        ['from model.card import CostEvent, ScopeCondition']),
    '_estimates': (
        ['_cost_avail', '_rarity_penalty', '_estimate_tributes_for_threshold',
         '_STAT_FUNC_TO_TYPE', '_TYPE_TO_STAT_FUNC'],
        ['import re',
         'from typing import Optional']),
    '_scope': (
        ['_populate_cost_scope_constraints', '_recompute_availability_from_scope',
         '_populate_availability_layers', '_postprocess_costs'],
        ['import re',
         'from model.card import CostAtom, ScopeCondition',
         'from ._events import _build_cost_events']),
    '_extract': (
        ['_extract_threshold_costs', '_extract_material_costs'],
        ['import re',
         'from model.card import CostAtom, ThresholdConvergeInfo',
         'from ._estimates import _estimate_tributes_for_threshold, _TYPE_TO_STAT_FUNC']),
}

INIT_REEXPORTS = {
    '_core': ['extract_costs'],
    '_tables': ['DEFAULT_AVAILABILITY_FACTORS'],
}

if __name__ == '__main__':
    write_package(SRC, PKG, MODULES, BASE, INIT_REEXPORTS,
                  header_doc='由 cost_extractor.py 拆出')
