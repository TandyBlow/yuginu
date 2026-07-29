"""split_atom_missing.py — 把 parser/atom_missing.py 切成 atom_missing/ 包。

函数手术(阶段1, surgery_atom_missing.py 已做)后: _extract_missing_atoms 从 660 行降到 ~25
(按 atom 类别切 4 段为 _extract_atoms_group1-4, 各 124/180/177/166 行)。
本脚本做阶段2 机械切片, 7 顶层块 → 6 子模块, 均 <200:
- _core.py:    _extract_missing_atoms(主, 协调4 group) + _get_scopes_for_extraction
- _group1.py:  _extract_atoms_group1(NEGATIVE_AURA/PASSIVE/SELF_LP/BEHAVIOR/SUMMON_COST_REDUCTION)
- _group2.py:  _extract_atoms_group2(AURA免疫/ANTI_CHAIN/NEGATE/UNAFFECTED/装备类等)
- _group3.py:  _extract_atoms_group3(SET_IN_SLOT/MATERIAL_*/FUSION_SUBSTITUTE等)
- _group4.py:  _extract_atoms_group4(RITUAL/META_*/ZONE/MONSTER_ABILITY/ALT_WIN等)
- _passive.py: _detect_passive_implicit_summon_condition
group 函数体自含 import re + model.card(函数内, surgery 已加) → 各 group 模块无需 sibling import。
依赖: _core→{_group1..4}(仅 _extract_missing_atoms 调用 group)。
公开面零变更: atom_extractor/text_parser 的 from parser.atom_missing import _extract_missing_atoms
              / _detect_passive_implicit_summon_condition 继续生效。
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _slicer import write_package

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'scorer', 'parser', 'atom_missing.py')
PKG = os.path.join(ROOT, 'scorer', 'parser', 'atom_missing')

BASE = ""

MODULES = {
    '_core': (
        ['_extract_missing_atoms', '_get_scopes_for_extraction'],
        ['from ._group1 import _extract_atoms_group1',
         'from ._group2 import _extract_atoms_group2',
         'from ._group3 import _extract_atoms_group3',
         'from ._group4 import _extract_atoms_group4']),
    '_group1': (['_extract_atoms_group1'], []),
    '_group2': (['_extract_atoms_group2'], []),
    '_group3': (['_extract_atoms_group3'], []),
    '_group4': (['_extract_atoms_group4'], []),
    '_passive': (['_detect_passive_implicit_summon_condition'], []),
}

INIT_REEXPORTS = {
    '_core': ['_extract_missing_atoms'],
    '_passive': ['_detect_passive_implicit_summon_condition'],
}

if __name__ == '__main__':
    write_package(SRC, PKG, MODULES, BASE, INIT_REEXPORTS,
                  header_doc='由 atom_missing.py 拆出')
