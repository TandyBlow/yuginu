"""split_scope_extractor.py — 把 parser/scope_extractor.py 切成 scope_extractor/ 包。

函数手术(阶段1, surgery_scope_extractor.py 已做)后: extract_scope 从 255 行降到 ~155
(抽 _extract_identity_scopes / _extract_extended_scopes 两个独立纯函数)。
本脚本做阶段2 机械切片, 20 顶层块 → 6 子模块, 均 <200:
- _patterns.py:  12 个正则/数据表(RACE/ATTRIBUTE/.../CONTROL_PATTERNS, COMPOSITE_SCOPE_PATTERN, _QUANTITY_PREFIX_CHARS)
- _helpers.py:   _detect_negation_in_context/_strip_quantity_prefix/_build_race_or_attr
- _core.py:      extract_scope
- _identity.py:  _extract_identity_scopes(SELF_ONLY/ARCHETYPE/EXACT_NAME)
- _extended.py:  _extract_extended_scopes(LINK_STATE/SPATIAL/ZONE/CHAIN_REFERENCE)
- _scopes.py:    extract_scopes/extract_scopes_from_part(OR 分割版)
依赖无环: _core→{_patterns,_helpers,_identity,_extended}, _helpers→_patterns, _scopes→{_patterns,_helpers}
公开面零变更: text_parser/atom_extractor 的 from parser.scope_extractor import extract_scope 继续生效。
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _slicer import write_package

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'scorer', 'parser', 'scope_extractor.py')
PKG = os.path.join(ROOT, 'scorer', 'parser', 'scope_extractor')

BASE = ""

MODULES = {
    '_patterns': (
        ['RACE_PATTERNS', 'ATTRIBUTE_PATTERNS', 'LEVEL_PATTERNS', 'ARCHETYPE_PATTERNS',
         'ABILITY_PATTERNS', 'CARD_TYPE_PATTERNS', 'MONSTER_CARD_TYPE_PATTERNS',
         'SUMMON_TYPE_PATTERNS', 'BATTLE_POSITION_PATTERNS', 'CONTROL_PATTERNS',
         'COMPOSITE_SCOPE_PATTERN', '_QUANTITY_PREFIX_CHARS'],
        []),
    '_helpers': (
        ['_detect_negation_in_context', '_strip_quantity_prefix', '_build_race_or_attr'],
        ['import re',
         'from model.card import ScopeCondition',
         'from ._patterns import _QUANTITY_PREFIX_CHARS']),
    '_core': (
        ['extract_scope'],
        ['import re',
         'from typing import List',
         'from model.card import Card, ScopeCondition',
         'from ._patterns import RACE_PATTERNS, ATTRIBUTE_PATTERNS, LEVEL_PATTERNS, '
         'SUMMON_TYPE_PATTERNS, BATTLE_POSITION_PATTERNS, CONTROL_PATTERNS',
         'from ._helpers import _build_race_or_attr',
         'from ._identity import _extract_identity_scopes',
         'from ._extended import _extract_extended_scopes']),
    '_identity': (
        ['_extract_identity_scopes'],
        ['import re',
         'from typing import Set',
         'from model.card import Card, ScopeCondition']),
    '_extended': (
        ['_extract_extended_scopes'],
        ['import re',
         'from model.card import ScopeCondition']),
    '_scopes': (
        ['extract_scopes', 'extract_scopes_from_part'],
        ['import re',
         'from typing import List, Optional',
         'from model.card import Card, ScopeCondition, ScopeGroup',
         'from ._patterns import RACE_PATTERNS, ABILITY_PATTERNS, ATTRIBUTE_PATTERNS, '
         'LEVEL_PATTERNS, ARCHETYPE_PATTERNS, CARD_TYPE_PATTERNS, '
         'MONSTER_CARD_TYPE_PATTERNS, SUMMON_TYPE_PATTERNS, BATTLE_POSITION_PATTERNS, '
         'CONTROL_PATTERNS',
         'from ._helpers import _build_race_or_attr']),
}

INIT_REEXPORTS = {
    '_core': ['extract_scope'],
    '_scopes': ['extract_scopes', 'extract_scopes_from_part'],
}

if __name__ == '__main__':
    write_package(SRC, PKG, MODULES, BASE, INIT_REEXPORTS,
                  header_doc='由 scope_extractor.py 拆出')
