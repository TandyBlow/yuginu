"""split_atom_catalog.py — 把 registry/atom_catalog.py 切成 atom_catalog/ 包。

纯结构拆分: 371 行 → 五子模块, 均 <200。
ATOM_CATALOG 单表 ~308 行超 200, 已在源文件内等价拆成 _CATALOG_A/B/C 三段
(A=抽检索堆墓回收特召, B=去除无效封锁保护LP数值, C=战斗装备杂项) + 合并行。
切片后:
- _spec.py:        AtomSpec dataclass
- _data_a/b/c.py:  三段 catalog 子字典(私有, 不 re-export)
- _derived.py:     ATOM_CATALOG 合并 + 4 build_* + 4 预计算常量
- __init__.py:     re-export 公开面
公开面零变更: probability_tables(13文件)/syn/causal_chain/combo_search 的
`from registry.atom_catalog import ...` 全部继续生效。等价性由 refactor_equiv.py 兜底。
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _slicer import write_package

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'scorer', 'registry', 'atom_catalog.py')
PKG = os.path.join(ROOT, 'scorer', 'registry', 'atom_catalog')

BASE = ""  # 无全局 import; 各模块用 siblings 按需 import

MODULES = {
    '_spec': (
        ['AtomSpec'],
        ['from dataclasses import dataclass, field']),
    '_data_a': (
        ['_CATALOG_A'],
        ['from ._spec import AtomSpec']),
    '_data_b': (
        ['_CATALOG_B'],
        ['from ._spec import AtomSpec']),
    '_data_c': (
        ['_CATALOG_C'],
        ['from ._spec import AtomSpec']),
    '_derived': (
        ['ATOM_CATALOG', 'build_base_values', 'build_atom_to_events',
         'build_event_to_atoms', 'build_damage_factors',
         'ATOM_BASE_VALUES', 'ATOM_TO_EVENTS', 'EVENT_TO_ATOMS',
         'ATOM_DAMAGE_FACTORS'],
        ['from collections import defaultdict',
         'from ._spec import AtomSpec',
         'from ._data_a import _CATALOG_A',
         'from ._data_b import _CATALOG_B',
         'from ._data_c import _CATALOG_C']),
}

INIT_REEXPORTS = {
    '_spec': ['AtomSpec'],
    '_derived': ['ATOM_CATALOG', 'ATOM_BASE_VALUES', 'ATOM_TO_EVENTS',
                 'EVENT_TO_ATOMS', 'ATOM_DAMAGE_FACTORS',
                 'build_base_values', 'build_atom_to_events',
                 'build_event_to_atoms', 'build_damage_factors'],
}

if __name__ == '__main__':
    write_package(SRC, PKG, MODULES, BASE, INIT_REEXPORTS,
                  header_doc='由 atom_catalog.py 拆出')
