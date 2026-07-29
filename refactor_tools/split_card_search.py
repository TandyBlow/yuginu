"""split_card_search.py — 把 database/card_search.py 切成 card_search/ 包。

函数手术(阶段1, surgery_card_search.py 已做)后: search_cards 从 358 行降到 ~68
(按 SQL 条件类别切 5 段为 _apply_*_filters helper)。
本脚本做阶段2 机械切片, 顶层块 → 7 子模块, 均 <200:
- _constants.py:     24 TYPE_* + 7 ATTR_* + ATTRIBUTE_MAP/REVERSE + RACE_MAP/REVERSE + BANLIST_STATUS_MAP + RARITY_LIST
- _criteria.py:      CardSearchCriteria dataclass
- _subtypes.py:      _get_monster/spell/trap_subtype_bitmask
- _python_filter.py: _python_filter(Python 层二次筛选)
- _filters_a.py:     _apply_name_type/_apply_attribute_level/_apply_atk_effect_filters
- _filters_b.py:     _add_setcode_filter + _apply_rarity_pack/_apply_flag_setcode_filters
- _core.py:          search_cards(SQL 构建主函数)
依赖无环: _core→{_criteria,_filters_a,_filters_b}, _filters_a/_filters_b/_subtypes→_constants, _python_filter→(独立)。
公开面零变更: card_db.py 的 from .card_search import (CardSearchCriteria, search_cards, _python_filter) 继续生效。
refactor_equiv 不覆盖 search_cards → 阶段2 用 search 抽查 md5 补验证。
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _slicer import write_package

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'scorer', 'database', 'card_search.py')
PKG = os.path.join(ROOT, 'scorer', 'database', 'card_search')

BASE = ""

TYPE_CONSTS = ['TYPE_MONSTER', 'TYPE_SPELL', 'TYPE_TRAP', 'TYPE_NORMAL', 'TYPE_EFFECT',
               'TYPE_FUSION', 'TYPE_RITUAL', 'TYPE_TRAP_MONSTER', 'TYPE_SPIRIT', 'TYPE_UNION',
               'TYPE_GEMINI', 'TYPE_TUNER', 'TYPE_SYNCHRO', 'TYPE_TOKEN', 'TYPE_QUICKPLAY',
               'TYPE_CONTINUOUS', 'TYPE_EQUIP', 'TYPE_FIELD', 'TYPE_COUNTER', 'TYPE_FLIP',
               'TYPE_TOON', 'TYPE_XYZ', 'TYPE_PENDULUM', 'TYPE_LINK']
ATTR_CONSTS = ['ATTR_EARTH', 'ATTR_WATER', 'ATTR_FIRE', 'ATTR_WIND', 'ATTR_LIGHT', 'ATTR_DARK', 'ATTR_DIVINE']

MODULES = {
    '_constants': (
        TYPE_CONSTS + ATTR_CONSTS +
        ['ATTRIBUTE_MAP', 'ATTRIBUTE_REVERSE', 'RACE_MAP', 'RACE_REVERSE',
         'BANLIST_STATUS_MAP', 'RARITY_LIST'],
        []),
    '_criteria': (
        ['CardSearchCriteria'],
        ['from __future__ import annotations',
         'from dataclasses import dataclass, field',
         'from typing import Optional']),
    '_subtypes': (
        ['_get_monster_subtype_bitmask', '_get_spell_subtype_bitmask', '_get_trap_subtype_bitmask'],
        ['from ._constants import (' +
         ', '.join(['TYPE_NORMAL', 'TYPE_EFFECT', 'TYPE_FUSION', 'TYPE_SYNCHRO', 'TYPE_XYZ',
                    'TYPE_LINK', 'TYPE_RITUAL', 'TYPE_PENDULUM', 'TYPE_TUNER', 'TYPE_FLIP',
                    'TYPE_TOON', 'TYPE_SPIRIT', 'TYPE_UNION', 'TYPE_GEMINI', 'TYPE_TOKEN',
                    'TYPE_SPELL', 'TYPE_TRAP', 'TYPE_QUICKPLAY', 'TYPE_CONTINUOUS',
                    'TYPE_EQUIP', 'TYPE_FIELD', 'TYPE_COUNTER']) + ')']),
    '_python_filter': (
        ['_python_filter'],
        ['from __future__ import annotations',
         'import re']),
    '_filters_a': (
        ['_apply_name_type_filters', '_apply_attribute_level_filters', '_apply_atk_effect_filters'],
        ['from ._constants import TYPE_MONSTER, TYPE_SPELL, TYPE_TRAP, TYPE_XYZ, '
         'TYPE_LINK, TYPE_PENDULUM, ATTRIBUTE_MAP, RACE_MAP']),
    '_filters_b': (
        ['_add_setcode_filter', '_apply_rarity_pack_filters', '_apply_flag_setcode_filters'],
        ['from ._constants import TYPE_TUNER, TYPE_FLIP, TYPE_TOON, TYPE_SPIRIT, TYPE_UNION, '
         'TYPE_GEMINI, TYPE_PENDULUM, TYPE_EFFECT, TYPE_NORMAL, BANLIST_STATUS_MAP']),
    '_core': (
        ['search_cards'],
        ['from __future__ import annotations',
         'import sqlite3',
         'from ._criteria import CardSearchCriteria',
         'from ._filters_a import _apply_name_type_filters, _apply_attribute_level_filters, '
         '_apply_atk_effect_filters',
         'from ._filters_b import _apply_rarity_pack_filters, _apply_flag_setcode_filters']),
}

INIT_REEXPORTS = {
    '_criteria': ['CardSearchCriteria'],
    '_core': ['search_cards'],
    '_python_filter': ['_python_filter'],
}

if __name__ == '__main__':
    write_package(SRC, PKG, MODULES, BASE, INIT_REEXPORTS,
                  header_doc='由 card_search.py 拆出')
