#!/usr/bin/env python3
"""split_mat.py — 把 scoring/mat.py 逐字切成 mat/ 包。

前置: surgery_mat.py 已把 3 个 >200 行函数(_calc_db/_calc_obb/_calc_vul)手术为
顶层 phase 函数(_db_phase1-3 / _obb_break_loop,_obb_tail / _vul_prologue+_vul_phaseA-D),
所有顶层块均 <200 行。本脚本做阶段2 机械切片: 22 顶层块 → 13 子模块, 均 <200。

布局(按调用图):
  _common.py       : _profile_opponent / expected_hand_prob / estimate_opponent_removal_density  (叶共享)
  _api.py          : calculate_mat / get_disruption_power                                          (公开面)
  db.py            : _calc_db / _db_phase2 / _db_phase3
  db_phase1.py     : _db_phase1   (单独, 与 db.py 合并会超200)
  obb.py           : _calc_obb / _obb_break_loop / _obb_tail
  vul.py           : _calc_vul    (orchestrator, import 全部 phase)
  vul_prologue.py  : _vul_prologue
  vul_phaseA.py    : _vul_phaseA
  vul_phaseB.py    : _vul_phaseB
  vul_phaseC.py    : _vul_phaseC1
  vul_phaseC2.py   : _vul_phaseC2
  vul_phaseD.py    : _vul_phaseD
  vul_helpers.py   : evaluate_self_departure_vulnerability / _calc_pendulum_matchup_factor

sibling import 按调用图配:
  _api→{db,obb,vul,vul_helpers}  db→{_common}  obb→{_common,isd_extensions}
  vul→{_common,vul_prologue,vul_phaseA-D}  vul_prologue→{_common}
  vul_phaseD→{_common,vul_helpers}  vul_helpers→{_common}
纯结构搬运, 公开面(calculate_mat)经 __init__ 重导出, 导入路径不变。
等价性由 refactor_equiv.py check 兜底。
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _slicer import write_package

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'scorer', 'scoring', 'mat.py')
PKG = os.path.join(ROOT, 'scorer', 'scoring', 'mat')

BASE = (
    "from math import comb\n"
    "import re\n"
    "from model.card import Card, CardType, MonsterType, Effect, TriggerCondition, TrapType\n"
    "from utils import clamp\n"
)

MODULES = {
    '_common': (
        ['_profile_opponent', 'expected_hand_prob', 'estimate_opponent_removal_density'],
        []),
    'db_phase1': (
        ['_db_phase1'],
        []),
    'db': (
        ['_calc_db', '_db_phase2', '_db_phase3'],
        ['from .db_phase1 import _db_phase1',
         'from ._common import _profile_opponent, expected_hand_prob']),
    'obb_loop': (
        ['_obb_break_loop'],
        []),
    'obb': (
        ['_calc_obb', '_obb_tail'],
        ['from .obb_loop import _obb_break_loop',
         'from ._common import _profile_opponent',
         'from scoring.isd_extensions import toon_obb_bonus']),
    'vul_phaseA': (['_vul_phaseA'], []),
    'vul_phaseB': (['_vul_phaseB'], []),
    'vul_phaseC': (['_vul_phaseC1'], []),
    'vul_phaseC2': (['_vul_phaseC2'], []),
    'vul_phaseD': (
        ['_vul_phaseD'],
        ['from ._common import estimate_opponent_removal_density',
         'from .vul_helpers import evaluate_self_departure_vulnerability']),
    'vul_prologue': (
        ['_vul_prologue'],
        ['from ._common import _profile_opponent']),
    'vul_helpers': (
        ['evaluate_self_departure_vulnerability', '_calc_pendulum_matchup_factor'],
        ['from ._common import _profile_opponent']),
    'vul': (
        ['_calc_vul'],
        ['from ._common import _profile_opponent',
         'from .vul_prologue import _vul_prologue',
         'from .vul_phaseA import _vul_phaseA',
         'from .vul_phaseB import _vul_phaseB',
         'from .vul_phaseC import _vul_phaseC1',
         'from .vul_phaseC2 import _vul_phaseC2',
         'from .vul_phaseD import _vul_phaseD']),
    '_api': (
        ['calculate_mat', 'get_disruption_power'],
        ['from .db import _calc_db',
         'from .obb import _calc_obb',
         'from .vul import _calc_vul',
         'from .vul_helpers import _calc_pendulum_matchup_factor']),
}

INIT_REEXPORTS = {
    '_api': ['calculate_mat', 'get_disruption_power'],
    '_common': ['expected_hand_prob', 'estimate_opponent_removal_density'],
}

if __name__ == '__main__':
    write_package(SRC, PKG, MODULES, BASE, INIT_REEXPORTS,
                  header_doc='由 mat.py 拆出(surgery 后切片)')
