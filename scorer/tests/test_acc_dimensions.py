#!/usr/bin/env python3
"""SEARCH_ACC / COND / DDA 维度测试——卡组尺寸守卫、下满折扣、卡类过滤、金值锁定。

覆盖：
- DDA 归一化：deck_size = max(len(deck), 40) 守卫、min(10) 封顶（_dda）
- SEARCH：下满 3 副本 ×0.7（P17 边际价值递减）、中文卡类过滤表（_search_util）
- COND/SEARCH：覆盖卡组上的金值锁定（值源同 test_acc_golden）

运行：python -m unittest scorer.tests.test_acc_dimensions（仓库根目录）
"""
import os
import sys
import unittest

_sys_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, _sys_dir)

from database.card_db import CardDatabase, TYPE_MONSTER, TYPE_SPELL
from model.card import Card
from parser.text_parser import segment_card

_ROOT = os.path.abspath(os.path.join(_sys_dir, '..'))
_db = None
_deck = None


def _get_db():
    global _db
    if _db is None:
        _db = CardDatabase(os.path.join(_sys_dir, 'cards.cdb'),
                           os.path.join(_ROOT, 'strings.conf'))
    return _db


def _get_deck():
    global _deck
    if _deck is None:
        deck_path = os.path.join(_ROOT, 'decks', '_regression_coverage.ydk')
        _deck = [segment_card(c) for c in _get_db().load_deck(deck_path)]
    return _deck


class TestDdaNormalization(unittest.TestCase):
    """DDA = min(10, raw / (max(len(D),40)/40) × 3)。"""

    def test_small_deck_guard(self):
        import scoring.acc._dda as dda_mod
        from scoring.acc._dda import _calculate_dda
        raw_backup = dda_mod.demand_driven_accessibility_bonus
        dda_mod.demand_driven_accessibility_bonus = lambda c, d: 2.0
        try:
            deck = [Card(cid=i, cname=f'卡{i}', ctype=TYPE_MONSTER, clevel=1) for i in range(39)]
            # 39 张 < 40 → deck_size 按 40 计 → 2/(40/40)×3 = 6.0（无守卫会是 6.154）
            self.assertAlmostEqual(_calculate_dda(deck[0], deck), 6.0)
        finally:
            dda_mod.demand_driven_accessibility_bonus = raw_backup

    def test_cap_at_ten(self):
        import scoring.acc._dda as dda_mod
        from scoring.acc._dda import _calculate_dda
        raw_backup = dda_mod.demand_driven_accessibility_bonus
        dda_mod.demand_driven_accessibility_bonus = lambda c, d: 5.0
        try:
            deck = [Card(cid=i, cname=f'卡{i}', ctype=TYPE_MONSTER, clevel=1) for i in range(40)]
            self.assertAlmostEqual(_calculate_dda(deck[0], deck), 10.0)  # 5/1×3=15 → 封顶
        finally:
            dda_mod.demand_driven_accessibility_bonus = raw_backup


class TestSearchAcc(unittest.TestCase):
    """SEARCH 下满折扣 + 中文卡类过滤。"""

    def test_three_copies_diminishing(self):
        from scoring.acc import _calculate_searchability
        deck = _get_deck()
        by_name = {c.cname: c for c in deck}
        target = by_name['骷髅寺院']
        three_copies = [c for c in deck if c.cname != '骷髅寺院'] + [target] * 3
        # 单副本已被检索分顶到 10；下满 3 副本 → ×0.7 = 7.0
        self.assertEqual(_calculate_searchability(target, three_copies), 7.0)
        self.assertEqual(_calculate_searchability(target, deck), 10)

    def test_cn_card_type_matches(self):
        from scoring.acc._search_util import _search_cn_card_type_matches
        # 魔陷限定 scope 够不到怪兽；怪兽限定够不到魔陷
        self.assertTrue(_search_cn_card_type_matches('SPELL', '魔法·陷阱卡'))
        self.assertTrue(_search_cn_card_type_matches('TRAP', '魔法·陷阱卡'))
        self.assertFalse(_search_cn_card_type_matches('MONSTER', '魔法·陷阱卡'))
        self.assertTrue(_search_cn_card_type_matches('MONSTER', '怪兽'))
        self.assertFalse(_search_cn_card_type_matches('SPELL', '怪兽'))

    def test_search_bounds_whole_deck(self):
        from scoring.acc import _calculate_searchability
        deck = _get_deck()
        for card in deck:
            with self.subTest(card=card.cname):
                v = _calculate_searchability(card, deck)
                self.assertGreaterEqual(v, 0.0)
                self.assertLessEqual(v, 10.0)


class TestCondGolden(unittest.TestCase):
    """COND 金值锁定（值源：dims 基线 2026-10-02）。"""

    # (卡名, COND) —— 覆盖仪式(8.7)/上级效果(9.35)/融合(9.5)/无条件(10)/陷阱(10)
    GOLDEN = [
        ("异色眼重力龙", 8.7),
        ("地狱的门番 伊尔·布拉德", 9.35),
        ("召唤兽 俄刻阿诺斯", 9.5),
        ("骷髅寺院", 10),
        ("恶魔的骰子", 10),
    ]

    def test_cond_values(self):
        from scoring.acc import _calculate_conditions
        deck = _get_deck()
        by_name = {c.cname: c for c in deck}
        for name, expected in self.GOLDEN:
            with self.subTest(card=name):
                self.assertEqual(_calculate_conditions(by_name[name], deck), expected)

    def test_cond_bounds_whole_deck(self):
        from scoring.acc import _calculate_conditions
        deck = _get_deck()
        for card in deck:
            with self.subTest(card=card.cname):
                v = _calculate_conditions(card, deck)
                self.assertGreaterEqual(v, 0.0)
                self.assertLessEqual(v, 10.0)


if __name__ == '__main__':
    unittest.main()
