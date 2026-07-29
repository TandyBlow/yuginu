"""split_moves.py — 把 synergy/combo_search/moves.py 切成 moves/ 子包。

纯结构搬运: 203 行 → 2 子模块(2 个函数本来就各自独立 <200, 只是合在一起超 200)。
- _public.py: generate_legal_moves(公开API, spec §3.2 签名)
- _bfs.py:    _bfs_generate_moves(BFS 内部用, 返回状态转换)
两函数用不同的 model.card/.atoms/.cost/.state 名字 → siblings 按各自实际引用配(基于代码分析)。
公开面零变更: combo_search/__init__.py 的 from .moves import generate_legal_moves
              和 search.py 的 from .moves import _bfs_generate_moves 继续生效(经 __init__ re-export)。
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _slicer import write_package

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'scorer', 'synergy', 'combo_search', 'moves.py')
PKG = os.path.join(ROOT, 'scorer', 'synergy', 'combo_search', 'moves')

BASE = ""

MODULES = {
    '_public': (
        ['generate_legal_moves'],
        ['from typing import List, Tuple',
         'from model.card import CardType, MonsterType, TriggerCondition',
         'from ..atoms import has_atom_type',
         'from ..classify import resolve_search_scope',
         'from ..cost import can_pay_cost',
         'from ..state import GameState']),
    '_bfs': (
        ['_bfs_generate_moves'],
        ['from typing import Dict, List, Tuple',
         'from model.card import Card, CardType, MonsterType, TriggerCondition, FrequencyRestriction',
         'from ..atoms import _scope_matches_card',
         'from ..cost import _apply_cost_to_state, can_pay_cost',
         'from ..state import GameState, _clone_state']),
}

INIT_REEXPORTS = {
    '_public': ['generate_legal_moves'],
    '_bfs': ['_bfs_generate_moves'],
}

if __name__ == '__main__':
    write_package(SRC, PKG, MODULES, BASE, INIT_REEXPORTS,
                  header_doc='由 moves.py 拆出')
