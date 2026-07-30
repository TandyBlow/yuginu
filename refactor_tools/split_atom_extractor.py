"""split_atom_extractor.py — 把 parser/atom_extractor.py 切成 atom_extractor/ 包。

Post-surgery: extract_atoms 的 14 个 section(A-N) 已抽为 helper。
尚超200: _extract_misc_atoms(345), _extract_ss(272) — 拆到独立模块, 后续手术。

模块(~13):
  _core.py           — extract_atoms, parse_atoms, _is_negate_context
  _atoms_a_n.py      — 14 _extract_atoms_[a-n] helpers (被 _core 调用)
  _protection.py     — _extract_protection
  _misc_atoms.py     — _extract_misc_atoms (345, 待手术)
  _place.py          — _extract_place
  _ss.py             — _extract_ss (272, 待手术)
  _removal.py        — _extract_removal
  _negate.py         — _extract_negate
  _lock.py           — _extract_lock
  _bare_atoms.py     — _extract_bare_atoms
  _self_destruct.py  — _extract_self_destruct_consequence
  _annotate.py       — _annotate_return_position, annotate_data_source,
                       _annotate_source_locations_and, _ATOM_SOURCE_LAYERS

公开面: from parser.atom_extractor import extract_atoms, parse_atoms
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _slicer import write_package

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'scorer', 'parser', 'atom_extractor.py')
PKG = os.path.join(ROOT, 'scorer', 'parser', 'atom_extractor')

BASE = """import re
from model.card import (
    Card, CardType, AtomEffect, ScopeCondition, Rider, BattlePosition, TargetOwner,
)
from parser.scope_extractor import extract_scope
from parser.anaphoric_resolver import resolve_anaphoric_references, extract_antecedent_scope
"""

# === module assignments ===

M_CORE = ['extract_atoms', 'parse_atoms', '_is_negate_context']
M_ATOMS_A_N = [
    '_extract_atoms_a', '_extract_atoms_b', '_extract_atoms_c',
    '_extract_atoms_d', '_extract_atoms_e', '_extract_atoms_f',
    '_extract_atoms_g', '_extract_atoms_h', '_extract_atoms_i',
    '_extract_atoms_j', '_extract_atoms_k', '_extract_atoms_l',
    '_extract_atoms_m', '_extract_atoms_n',
]
M_PROTECTION = ['_extract_protection']
M_MISC_ATOMS = ['_extract_misc_atoms']
M_PLACE = ['_extract_place']
M_SS = ['_extract_ss']
M_REMOVAL = ['_extract_removal']
M_NEGATE = ['_extract_negate']
M_LOCK = ['_extract_lock']
M_BARE_ATOMS = ['_extract_bare_atoms']
M_SELF_DESTRUCT = ['_extract_self_destruct_consequence']
M_ANNOTATE = [
    '_annotate_return_position', '_ATOM_SOURCE_LAYERS',
    'annotate_data_source', '_annotate_source_locations_and',
]

# === sibling imports ===
# _core needs ALL helpers
CORE_SIB = [
    'from ._atoms_a_n import (',
    '    _extract_atoms_a, _extract_atoms_b, _extract_atoms_c,',
    '    _extract_atoms_d, _extract_atoms_e, _extract_atoms_f,',
    '    _extract_atoms_g, _extract_atoms_h, _extract_atoms_i,',
    '    _extract_atoms_j, _extract_atoms_k, _extract_atoms_l,',
    '    _extract_atoms_m, _extract_atoms_n,',
    ')',
    'from ._protection import _extract_protection',
    'from ._misc_atoms import _extract_misc_atoms',
    'from ._place import _extract_place',
    'from ._ss import _extract_ss',
    'from ._removal import _extract_removal',
    'from ._negate import _extract_negate',
    'from ._lock import _extract_lock',
    'from ._bare_atoms import _extract_bare_atoms',
    'from ._self_destruct import _extract_self_destruct_consequence',
    'from ._annotate import _annotate_return_position, annotate_data_source, _annotate_source_locations_and',
    'from parser.atom_missing import _extract_missing_atoms',
]

SIB_NONE = []
# _atoms_a_n helpers call _extract_ss and _extract_place internally
SIB_ATOMS_A_N = [
    'from ._ss import _extract_ss',
    'from ._place import _extract_place',
    'from ._removal import _extract_removal',
    'from ._negate import _extract_negate',
    'from ._lock import _extract_lock',
    'from ._protection import _extract_protection',
    'from ._bare_atoms import _extract_bare_atoms',
]

MODULES = {
    '_core': (M_CORE, CORE_SIB),
    '_atoms_a_n': (M_ATOMS_A_N, SIB_ATOMS_A_N),
    '_protection': (M_PROTECTION, SIB_NONE),
    '_misc_atoms': (M_MISC_ATOMS, SIB_NONE),
    '_place': (M_PLACE, SIB_NONE),
    '_ss': (M_SS, SIB_NONE),
    '_removal': (M_REMOVAL, SIB_NONE),
    '_negate': (M_NEGATE, SIB_NONE),
    '_lock': (M_LOCK, SIB_NONE),
    '_bare_atoms': (M_BARE_ATOMS, SIB_NONE),
    '_self_destruct': (M_SELF_DESTRUCT, SIB_NONE),
    '_annotate': (M_ANNOTATE, SIB_NONE),
}

INIT_REEXPORTS = {
    '_core': ['extract_atoms', 'parse_atoms'],
}

if __name__ == '__main__':
    write_package(SRC, PKG, MODULES, BASE, INIT_REEXPORTS,
                  header_doc='由 atom_extractor.py 拆出')
