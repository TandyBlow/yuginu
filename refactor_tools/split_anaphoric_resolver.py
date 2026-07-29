"""split_anaphoric_resolver.py — 把 parser/anaphoric_resolver.py 切成 anaphoric_resolver/ 包。

照应词解析函数高度耦合：三个 resolve_* 入口调用 find_*/build_*/extract_* 助手，
助手间又互相引用。按职责拆 5 个子模块：
  constants        — logger + 常量集合(DEFAULT_SCOPE_GENERIC_ALL/ANAPHORA_PREFIXES/ANAPHORA_SUFFIXES) + log_warning
  finders_scan     — 顺序扫描/消费/替换/可数实体检索(find_all_anaphora_in_order 等)
  finders_nearest  — 最近实体描述检索(_find_nearest_entity_description / _find_antecedent)
  scopers          — scope 构建(build_scope_from_description / _build_scope_from_antecedent* / extract_antecedent_scope)
  resolvers_text   — 文本级入口(resolve_anaphoric_references(_consuming) / resolve_anaphoric_reference)
  resolvers_atoms  — 原子级入口(resolve_anaphoric_references_in_atoms)

跨模块调用经 sibling import 显式声明(__init__ 不用 bare-import，无注册副作用)。
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _slicer import write_package

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'scorer', 'parser', 'anaphoric_resolver.py')
PKG = os.path.join(ROOT, 'scorer', 'parser', 'anaphoric_resolver')

BASE = (
    "import re\n"
    "import logging\n"
    "from typing import Optional\n"
    "from model.card import AtomEffect, ScopeCondition\n"
)

SIB_CONSTS = []
SIB_FINDERS_SCAN = ['from .constants import ANAPHORA_PREFIXES, ANAPHORA_SUFFIXES']
SIB_FINDERS_NEAREST = ['from .constants import ANAPHORA_PREFIXES, ANAPHORA_SUFFIXES']
SIB_SCOPERS = []
SIB_RESOLVERS_TEXT = [
    'from .constants import log_warning, DEFAULT_SCOPE_GENERIC_ALL',
    'from .finders_scan import find_all_anaphora_in_order, find_recent_countable_entity, replace_anaphora_with_scopes',
    'from .finders_nearest import _find_nearest_entity_description',
    'from .scopers import _build_scope_from_antecedent, _build_scope_from_antecedent_text',
]
SIB_RESOLVERS_ATOMS = ['from .resolvers_text import resolve_anaphoric_references']

MODULES = {
    'constants': (
        ['logger', 'DEFAULT_SCOPE_GENERIC_ALL', 'ANAPHORA_PREFIXES', 'ANAPHORA_SUFFIXES', 'log_warning'],
        SIB_CONSTS,
    ),
    'finders_scan': (
        ['find_all_anaphora_in_order', 'is_consumed', 'replace_anaphora_with_scopes',
         'find_recent_countable_entity', 'find_nearest_entity_description'],
        SIB_FINDERS_SCAN,
    ),
    'finders_nearest': (
        ['_find_nearest_entity_description', '_find_antecedent'],
        SIB_FINDERS_NEAREST,
    ),
    'scopers': (
        ['build_scope_from_description', '_build_scope_from_antecedent',
         '_build_scope_from_antecedent_text', 'extract_antecedent_scope'],
        SIB_SCOPERS,
    ),
    'resolvers_text': (
        ['resolve_anaphoric_references_consuming', 'resolve_anaphoric_references',
         'resolve_anaphoric_reference'],
        SIB_RESOLVERS_TEXT,
    ),
    'resolvers_atoms': (
        ['resolve_anaphoric_references_in_atoms'],
        SIB_RESOLVERS_ATOMS,
    ),
}

# 公开面：re-export 全部非下划线开头的顶层名（私有助手随源名空间，下划线保留不导出）。
INIT_REEXPORTS = {
    'constants': ['DEFAULT_SCOPE_GENERIC_ALL', 'ANAPHORA_PREFIXES', 'ANAPHORA_SUFFIXES', 'log_warning'],
    'finders_scan': ['find_all_anaphora_in_order', 'is_consumed', 'replace_anaphora_with_scopes',
                     'find_recent_countable_entity', 'find_nearest_entity_description'],
    'finders_nearest': [],
    'scopers': ['build_scope_from_description', 'extract_antecedent_scope'],
    'resolvers_text': ['resolve_anaphoric_references_consuming', 'resolve_anaphoric_references',
                       'resolve_anaphoric_reference'],
    'resolvers_atoms': ['resolve_anaphoric_references_in_atoms'],
}

if __name__ == '__main__':
    write_package(SRC, PKG, MODULES, BASE, INIT_REEXPORTS,
                  header_doc='由 anaphoric_resolver.py 拆出')
