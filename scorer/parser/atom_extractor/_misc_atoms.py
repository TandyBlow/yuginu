"""_misc_atoms — 由 atom_extractor.py 拆出，杂项原子提取入口"""

import re
from model.card import (
    Card, CardType, AtomEffect, ScopeCondition, Rider, BattlePosition, TargetOwner,
)
from parser.scope_extractor import extract_scope
from parser.anaphoric_resolver import resolve_anaphoric_references, extract_antecedent_scope

from ._misc_level import _extract_misc_level
from ._misc_field import _extract_misc_field
from ._misc_offense import _extract_misc_offense
from ._misc_meta import _extract_misc_meta

def _extract_misc_atoms(atoms: list[AtomEffect], text: str, card: Card,
                        _anaphoric_pos: int = -1, _original_text: str = ""):
    """补充24：提取杂项原子类型，委托各子模块处理"""
    _extract_misc_level(atoms, text, card)
    _extract_misc_field(atoms, text, card)
    _extract_misc_offense(atoms, text, card, _anaphoric_pos, _original_text)
    _extract_misc_meta(atoms, text, card)
