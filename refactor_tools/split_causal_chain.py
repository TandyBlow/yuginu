"""split_causal_chain.py — 把 scorer/synergy/causal_chain.py 切成 causal_chain/ 包。

模块划分（≤185 行硬约束, detect_closed_loops 单独占一模块）:
  chains.py      — 因果链 DFS (ATOM_TO_EVENT/EVENT_TO_ATOMS 映射 + find/_dfs/bonus + _get_new_state)
  bfs.py         — BFS 路径搜索 (bfs_causal_paths + detect_closed_loops_in_deck)
  closed_loops.py— 闭环检测主函数 detect_closed_loops (170 行, 单独成块)
  _loop_helpers.py — 闭环辅助 (_find_all_cycles + _evaluate_pendulum_loop_stability)
  ti_match.py    — TI 匹配 + loop bonus (TiMatchResult/check_ti_match/pairwise/card_ti/loop_bonus)

跨模块调用:
  calculate_chain_bonus (chains) -> detect_closed_loops (closed_loops)
  bfs_causal_paths        (bfs)   -> check_ti_match, _get_new_state (ti_match, chains)
  detect_closed_loops     (closed_loops) -> _find_all_cycles, _evaluate_pendulum_loop_stability (_loop_helpers)

公开面保持: syn.py:339 `from synergy.causal_chain import calculate_chain_bonus` 不受影响。
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _slicer import write_package

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'scorer', 'synergy', 'causal_chain.py')
PKG = os.path.join(ROOT, 'scorer', 'synergy', 'causal_chain')

# 源文件顶层 imports 逐字照搬
BASE = (
    "from typing import Optional, List\n"
    "from dataclasses import dataclass, field\n"
    "from model.card import Card, Effect, AtomEffect, TriggerCondition, ClosedLoop, LoopEdge\n"
    "from utils import clamp\n"
    "from registry.atom_catalog import ATOM_TO_EVENTS\n"
)

# (members, siblings)
MODULES = {
    'chains': (
        ['ATOM_TO_EVENT', 'EVENT_TO_ATOMS', 'find_causal_chains', '_dfs_chain',
         'calculate_chain_bonus', '_get_new_state'],
        ['from .closed_loops import detect_closed_loops'],
    ),
    'bfs': (
        ['bfs_causal_paths', 'detect_closed_loops_in_deck'],
        ['from .chains import _get_new_state',
         'from .ti_match import check_ti_match, TiMatchResult'],
    ),
    'closed_loops': (
        ['detect_closed_loops'],
        ['from ._loop_helpers import _find_all_cycles, _evaluate_pendulum_loop_stability'],
    ),
    '_loop_helpers': (
        ['_find_all_cycles', '_evaluate_pendulum_loop_stability'],
        [],
    ),
    'ti_match': (
        ['TiMatchResult', 'check_ti_match', 'calculate_pairwise_ti',
         'calculate_card_ti_in_loop', 'calculate_loop_bonus'],
        [],
    ),
}

# __init__.py 公开面（外部消费者 + 框架点名函数 + 烟测目标）
INIT_REEXPORTS = {
    'chains': ['find_causal_chains', 'calculate_chain_bonus'],
    'bfs': ['bfs_causal_paths', 'detect_closed_loops_in_deck'],
    'closed_loops': ['detect_closed_loops'],
    'ti_match': ['TiMatchResult', 'check_ti_match', 'calculate_pairwise_ti',
                 'calculate_card_ti_in_loop', 'calculate_loop_bonus'],
}

if __name__ == '__main__':
    write_package(SRC, PKG, MODULES, BASE, INIT_REEXPORTS,
                  header_doc='由 causal_chain.py 拆出')
