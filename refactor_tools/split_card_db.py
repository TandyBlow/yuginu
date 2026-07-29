"""split_card_db.py — 把 database/card_db.py 切成 card_db/ 包(首个类拆分)。

surgery_card_db.py(阶段1)已把 CardDatabase 方法变 _impl_* 模块级函数 +
_impl_extract_text_inferred(_build_card 文本推断段抽出)。
本脚本做阶段2: write_package 切顶层块到 9 子模块(均<200):
  _constants.py:     TYPE_* (24) + ATTR_* (7) + ATTRIBUTE_MAP + RACE_MAP
  _decoders.py:      is_monster / determine_card_type / determine_monster_type /
                     determine_spell_type / determine_trap_type /
                     normalize_atk / normalize_def / decode_level / decode_link_arrows
  _string_table.py:  StringTable
  _raw_data.py:      RawCardData
  _builders.py:      _impl__build_card + _impl__normalize_atk + _impl__normalize_def
  _infer.py:         _impl_extract_text_inferred(_build_card 文本推断段抽出)
  _loaders.py:       _impl_resolve_alias / _impl_get_card_raw / _impl_get_archetypes /
                     _impl_get_card / _impl__load_card / _impl_get_card_by_name /
                     _impl_load_deck / _impl_load_deck_by_names / _impl_get_all_cards
  _search.py:        _impl_search / _impl__find_setcodes / _impl_search_ids /
                     _impl_search_quick + _ARCHETYPE_ALIASES
  _core.py:          CardDatabase 类(import _impl_* 赋值 + __init__)
  __init__.py:       re-export 全部公开名(CardDatabase + TYPE_* + ATTR_* +
                     ATTRIBUTE_MAP + RACE_MAP + determine_* + normalize_* +
                     decode_* + is_monster + StringTable + RawCardData)

import 用 ast 检测每子模块用到的 model.card 名 + re/dataclass + _constants 名(按需补)。
关键依赖:
  _core → {_builders,_loaders,_search,_string_table,_raw_data} + sqlite3
  _builders → {_constants, model.card, re}
  _loaders  → {model.card}
  _search   → {from ..card_search import CardSearchCriteria, search_cards, _python_filter}
公开面零变更: from database.card_db import CardDatabase 继续生效。
等价性由 refactor_equiv.py check 兜底。
"""
import os, sys, ast

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _slicer import write_package

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'scorer', 'database', 'card_db.py')
PKG = os.path.join(ROOT, 'scorer', 'database', 'card_db')

# model.card 里全部公开名(供 ast 检测匹配)
MODEL_CARD_NAMES = {
    'Card', 'CardType', 'MonsterType', 'SpellType', 'TrapType', 'Effect',
    'TriggerCondition', 'FrequencyRestriction', 'TimingWord', 'TargetType',
    'SummonOrigin', 'AtomEffect', 'CostAtom', 'Lock', 'ScopeCondition',
    'TriggerConstraint', 'CompoundTrigger', 'AlternativeTrigger',
    'ConditionalSelfDestruct',
}

# _constants.py 公开名(供 ast 检测跨模块引用)
CONSTANTS_NAMES = (
    [f'TYPE_{n}' for n in
     ['MONSTER', 'SPELL', 'TRAP', 'NORMAL', 'EFFECT', 'FUSION', 'RITUAL',
      'TRAP_MONSTER', 'SPIRIT', 'UNION', 'GEMINI', 'TUNER', 'SYNCHRO', 'TOKEN',
      'QUICKPLAY', 'CONTINUOUS', 'EQUIP', 'FIELD', 'COUNTER', 'FLIP', 'TOON',
      'XYZ', 'PENDULUM', 'LINK']] +
    ['ATTR_EARTH', 'ATTR_WATER', 'ATTR_FIRE', 'ATTR_WIND', 'ATTR_LIGHT',
     'ATTR_DARK', 'ATTR_DIVINE', 'ATTRIBUTE_MAP', 'RACE_MAP']
)

# 所有子模块名(用于 ast 检测跨子模块 _impl_* 引用 → 但 _impl_* 只在 _core 赋值, 无跨引用)
ALL_IMPL = [
    '_impl_resolve_alias', '_impl_get_card_raw', '_impl_get_archetypes',
    '_impl_get_card', '_impl__load_card', '_impl__build_card',
    '_impl__normalize_atk', '_impl__normalize_def', '_impl_get_card_by_name',
    '_impl_load_deck', '_impl_load_deck_by_names', '_impl_search',
    '_impl__find_setcodes', '_impl_search_ids', '_impl_get_all_cards',
    '_impl_search_quick', '_impl_extract_text_inferred',
]


def detect_deps(members):
    """对一组顶层块, ast 解析合并文本, 返回 (model_card 名, 是否用 re,
    是否用 Optional/dataclass/field, constants 引用名列表, _impl_* 引用名列表)。"""
    with open(SRC, encoding='utf-8') as f:
        text = f.read()
    blocks = parse_blocks_local(text)
    names = set()
    opt_names = {'Optional', 'dataclass', 'field'}
    found_opt = set()
    found_mc = set()
    found_const = set()
    found_impl = set()
    uses_re = False
    for m in members:
        body = blocks[m]
        # 块可能含签名+体, 整体解析(顶层块本就是合法 stmt)
        try:
            tree = ast.parse(body)
        except SyntaxError:
            # 兜底: 取函数体(去签名首行)再 parse 不现实, 直接 walk 名字
            tree = ast.parse('pass')
        for node in ast.walk(tree):
            if isinstance(node, ast.Name):
                n = node.id
                names.add(n)
                if n in MODEL_CARD_NAMES:
                    found_mc.add(n)
                if n in CONSTANTS_NAMES:
                    found_const.add(n)
                if n in ALL_IMPL:
                    found_impl.add(n)
                if n in opt_names:
                    found_opt.add(n)
            elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
                names.add(node.value.id)
        if 're.' in body or 'import re' in body:
            uses_re = True
    return (sorted(found_mc), uses_re, found_opt, sorted(found_const), sorted(found_impl))


def parse_blocks_local(text):
    """复用 _slicer.parse_blocks(已 import 为 write_package 的依赖, 这里重导)。"""
    from _slicer import parse_blocks
    return parse_blocks(text)


# 各子模块成员清单
TYPE_MEMBERS = [f'TYPE_{n}' for n in
                ['MONSTER', 'SPELL', 'TRAP', 'NORMAL', 'EFFECT', 'FUSION', 'RITUAL',
                 'TRAP_MONSTER', 'SPIRIT', 'UNION', 'GEMINI', 'TUNER', 'SYNCHRO', 'TOKEN',
                 'QUICKPLAY', 'CONTINUOUS', 'EQUIP', 'FIELD', 'COUNTER', 'FLIP', 'TOON',
                 'XYZ', 'PENDULUM', 'LINK']]
ATTR_MEMBERS = ['ATTR_EARTH', 'ATTR_WATER', 'ATTR_FIRE', 'ATTR_WIND',
                'ATTR_LIGHT', 'ATTR_DARK', 'ATTR_DIVINE', 'ATTRIBUTE_MAP', 'RACE_MAP']

CONSTANTS_MEMBERS = TYPE_MEMBERS + ATTR_MEMBERS
DECODERS_MEMBERS = ['is_monster', 'determine_card_type', 'determine_monster_type',
                    'determine_spell_type', 'determine_trap_type',
                    'normalize_atk', 'normalize_def', 'decode_level', 'decode_link_arrows']
BUILDERS_MEMBERS = ['_impl__build_card', '_impl__normalize_atk', '_impl__normalize_def']
INFER_MEMBERS = ['_impl_extract_text_inferred']
LOADERS_MEMBERS = ['_impl_resolve_alias', '_impl_get_card_raw', '_impl_get_archetypes',
                   '_impl_get_card', '_impl__load_card', '_impl_get_card_by_name',
                   '_impl_load_deck', '_impl_load_deck_by_names', '_impl_get_all_cards']
SEARCH_MEMBERS = ['_impl_search', '_impl__find_setcodes', '_impl_search_ids',
                  '_impl_search_quick', '_ARCHETYPE_ALIASES']

# ---- ast 检测每子模块依赖 ----
dep_const = detect_deps(CONSTANTS_MEMBERS)
dep_dec = detect_deps(DECODERS_MEMBERS)
dep_str = detect_deps(['StringTable'])
dep_raw = detect_deps(['RawCardData'])
dep_bld = detect_deps(BUILDERS_MEMBERS)
dep_inf = detect_deps(INFER_MEMBERS)
dep_ldr = detect_deps(LOADERS_MEMBERS)
dep_srch = detect_deps(SEARCH_MEMBERS)
dep_core = detect_deps(['CardDatabase'])

print("=== ast-detected deps ===")
for label, d in [('constants', dep_const), ('decoders', dep_dec), ('string_table', dep_str),
                 ('raw_data', dep_raw), ('builders', dep_bld), ('infer', dep_inf),
                 ('loaders', dep_ldr), ('search', dep_srch), ('core', dep_core)]:
    mc, uses_re, opt, const, impl = d
    print(f"  {label:14s}: model.card={mc} re={uses_re} opt={sorted(opt)} const={const} impl={impl}")


def build_siblings(label, deps):
    """按 ast 检测结果生成 sibling import 行。"""
    mc, uses_re, opt, const, impl = deps
    lines = []
    if uses_re:
        lines.append('import re')
    if 'dataclass' in opt or 'field' in opt:
        lines.append('from dataclasses import dataclass' + (', field' if 'field' in opt else ''))
    if 'Optional' in opt:
        lines.append('from typing import Optional')
    if mc:
        lines.append(f"from model.card import {', '.join(mc)}")
    if const:
        lines.append(f"from ._constants import {', '.join(const)}")
    return lines


siblings = {
    '_constants': [],
    '_decoders': build_siblings('decoders', dep_dec),
    '_string_table': build_siblings('string_table', dep_str),
    '_raw_data': build_siblings('raw_data', dep_raw),
    '_builders': build_siblings('builders', dep_bld),
    '_infer': build_siblings('infer', dep_inf),
    '_loaders': build_siblings('loaders', dep_ldr),
    '_search': build_siblings('search', dep_srch),
}

# _search 特殊: 用 ..card_search 的 CardSearchCriteria/search_cards/_python_filter
# ast 检测可能漏(因这些名是函数调用/参数标注), 强制补
search_extra = ['from ..card_search import CardSearchCriteria, search_cards, _python_filter']
# 去重保留顺序
seen = set()
srch_lines = []
for ln in siblings['_search'] + search_extra:
    if ln not in seen:
        seen.add(ln)
        srch_lines.append(ln)
siblings['_search'] = srch_lines

# _core: sqlite3 + StringTable/RawCardData/Card + 全部 _impl_* + _ARCHETYPE_ALIASES
core_lines = ['import sqlite3',
              'from ._string_table import StringTable',
              'from model.card import Card']
# _impl_* 按归属子模块引入
core_lines.append('from ._builders import _impl__build_card, _impl__normalize_atk, _impl__normalize_def')
core_lines.append('from ._infer import _impl_extract_text_inferred')
core_lines.append('from ._loaders import _impl_resolve_alias, _impl_get_card_raw, '
                  '_impl_get_archetypes, _impl_get_card, _impl__load_card, '
                  '_impl_get_card_by_name, _impl_load_deck, _impl_load_deck_by_names, '
                  '_impl_get_all_cards')
core_lines.append('from ._search import _impl_search, _impl__find_setcodes, '
                  '_impl_search_ids, _impl_search_quick, _ARCHETYPE_ALIASES')
siblings['_core'] = core_lines

MODULES = {
    '_constants': (CONSTANTS_MEMBERS, siblings['_constants']),
    '_decoders': (DECODERS_MEMBERS, siblings['_decoders']),
    '_string_table': (['StringTable'], siblings['_string_table']),
    '_raw_data': (['RawCardData'], siblings['_raw_data']),
    '_builders': (BUILDERS_MEMBERS, siblings['_builders']),
    '_infer': (INFER_MEMBERS, siblings['_infer']),
    '_loaders': (LOADERS_MEMBERS, siblings['_loaders']),
    '_search': (SEARCH_MEMBERS, siblings['_search']),
    '_core': (['CardDatabase'], siblings['_core']),
}

BASE = ""  # 无全局 import(各子模块 siblings 自含)

INIT_REEXPORTS = {
    '_core': ['CardDatabase'],
    '_constants': CONSTANTS_MEMBERS,
    '_decoders': DECODERS_MEMBERS,
    '_string_table': ['StringTable'],
    '_raw_data': ['RawCardData'],
    # _search.py 副作用引入 card_search 名, 原顶层 card_db.py 暴露这些 → 保持公开面
    '_search': ['CardSearchCriteria', 'search_cards', '_python_filter'],
}

if __name__ == '__main__':
    write_package(SRC, PKG, MODULES, BASE, INIT_REEXPORTS,
                  header_doc='由 card_db.py 拆出')
