"""split_aggregator.py — 把 scoring/aggregator.py 切成 aggregator/ 包。

纯结构拆分: 316 行 → 两子模块, 均 <200。
- core.py: score_card, score_deck, _extract_top_actions, _infer_deck_type
- iterative.py: score_all_cards_iteratively
跨模块调用分析: score_deck 调 _extract_top_actions/_infer_deck_type/score_card 均落在 core.py
内部; iterative.py 不调用 core.py 任何成员 → 无需 sibling import。
函数体内 lazy in-function import (recompute_*, validate_boundary_coverage 等) 由 _slicer
逐字搬运, 保持原样不 hoist。
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _slicer import write_package

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'scorer', 'scoring', 'aggregator.py')
PKG = os.path.join(ROOT, 'scorer', 'scoring', 'aggregator')

BASE = (
    "from model.card import Card, TriggerCondition\n"
    "from typing import Dict, List, Optional\n"
    "from probability_tables import WEIGHTS_WITH_OPPONENT, WEIGHTS_WITHOUT_OPPONENT, ICP_SCALE_FACTOR\n"
    "from utils import clamp\n"
    "from scoring.icp import calculate_icp\n"
    "from scoring.acc import calculate_acc\n"
    "from scoring.syn import calculate_syn, classify_roles_full\n"
    "from scoring.mat import calculate_mat\n"
    "from scoring.eff import calculate_efficiency\n"
    "from synergy.combo_search import search_combos, combo_bonus_for_card, ComboSearchResult\n"
    "from database.card_db import CardDatabase\n"
)

MODULES = {
    'score_card': (
        ['score_card'],
        []),
    'score_deck': (
        ['score_deck', '_extract_top_actions', '_infer_deck_type'],
        []),
    'iterative': (
        ['score_all_cards_iteratively'],
        []),
}

INIT_REEXPORTS = {
    'score_card': ['score_card'],
    'score_deck': ['score_deck'],
    'iterative': ['score_all_cards_iteratively'],
}

if __name__ == '__main__':
    write_package(SRC, PKG, MODULES, BASE, INIT_REEXPORTS,
                  header_doc='由 aggregator.py 拆出')
