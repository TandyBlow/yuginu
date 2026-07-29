"""split_coherence.py — 把 scorer/scoring/coherence.py 切成 coherence/ 包。

纯结构重构: calculate_coherence 调用 4 个 _check_* helper。按职责分两个子模块:
  - entrypoint: calculate_coherence + _check_normal_summon_competition + _check_role_balance
  - checks: _check_extra_deck_accessibility + _check_tribute_accessibility
calculate_coherence 的模块 from .checks import 两个 helper。
公开面 (calculate_coherence) 经 __init__.py 保持不变。
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _slicer import write_package

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'scorer', 'scoring', 'coherence.py')
PKG = os.path.join(ROOT, 'scorer', 'scoring', 'coherence')

BASE = (
    "from typing import Dict, List, Optional, Tuple\n"
    "from model.card import Card, CardType, MonsterType, TriggerCondition\n"
)

MODULES = {
    'entrypoint': (
        ['calculate_coherence', '_check_normal_summon_competition', '_check_role_balance'],
        ['from .checks import _check_extra_deck_accessibility, _check_tribute_accessibility'],
    ),
    'checks': (
        ['_check_extra_deck_accessibility', '_check_tribute_accessibility'],
        [],
    ),
}

INIT_REEXPORTS = {
    'entrypoint': ['calculate_coherence'],
}

if __name__ == '__main__':
    write_package(SRC, PKG, MODULES, BASE, INIT_REEXPORTS,
                  header_doc='由 coherence.py 拆出')
