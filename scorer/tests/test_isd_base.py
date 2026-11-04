#!/usr/bin/env python3
"""ISD 基础层测试——等级→基础分表 / 标签修正 / tribute_ease 公式（_isd_mdb）。

spec §4.1.1：Lv1-4=10.0，Lv5-6=7.0，Lv7+=4.0（Lv10+ 神卡=3.0）；
Spirit ×0.80（P43-GAP-2）、FLIP ×0.75（P26-I3）、调整 +0.5（D 中同调≥3，P23-G8）；
Lv5+ tribute_ease = min(1, 0.2 + 0.3·通召权/40 + 0.5·代祭品/40 + 0.7·Token中位/2)，
空卡组下塌缩为下限 0.2 → ISD = base + (10-base)×0.2。

运行：python -m unittest scorer.tests.test_isd_base（仓库根目录）
"""
import os
import sys
import unittest

_sys_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, _sys_dir)

from database.card_db import (TYPE_MONSTER, TYPE_EFFECT, TYPE_FLIP, TYPE_SPIRIT,
                              TYPE_TUNER, TYPE_SYNCHRO)
from model.card import Card
from scoring.acc._isd_mdb import _isd_main_deck_base

_MON = TYPE_MONSTER | TYPE_EFFECT


def _card(level=4, ctype=_MON, cid=999999):
    return Card(cid=cid, cname=f'裸测试卡{cid}', ctype=ctype, clevel=level)


class TestLevelBaseTable(unittest.TestCase):
    """等级→基础分表 + 空卡组 tribute_ease 下限 0.2。"""

    def test_low_levels_no_tribute(self):
        for lv in (1, 2, 3, 4):
            with self.subTest(level=lv):
                base, tribute_base, ease = _isd_main_deck_base(_card(lv), [_card(lv)])
                self.assertEqual((base, tribute_base, ease), (10.0, 10.0, 0.0))

    def test_level_5_6(self):
        # 7.0 + (10-7.0)×0.2 = 7.6；tribute_base 保存的是未含 ease 的 7.0
        for lv in (5, 6):
            with self.subTest(level=lv):
                base, tribute_base, ease = _isd_main_deck_base(_card(lv), [_card(lv)])
                self.assertAlmostEqual(base, 7.6)
                self.assertEqual(tribute_base, 7.0)
                self.assertAlmostEqual(ease, 0.2)

    def test_level_7_9(self):
        for lv in (7, 8, 9):
            with self.subTest(level=lv):
                base, tribute_base, ease = _isd_main_deck_base(_card(lv), [_card(lv)])
                self.assertAlmostEqual(base, 5.2)  # 4.0 + 6.0×0.2
                self.assertEqual(tribute_base, 4.0)

    def test_level_10_plus(self):
        for lv in (10, 12):
            with self.subTest(level=lv):
                base, tribute_base, ease = _isd_main_deck_base(_card(lv), [_card(lv)])
                self.assertAlmostEqual(base, 4.4)  # 3.0 + 7.0×0.2
                self.assertEqual(tribute_base, 3.0)


class TestTypeModifiers(unittest.TestCase):
    """Spirit/FLIP/TUNER 标签修正。"""

    def test_flip_multiplier(self):
        base, _tb, _e = _isd_main_deck_base(_card(ctype=_MON | TYPE_FLIP), [_card()])
        self.assertAlmostEqual(base, 7.5)  # 10 × 0.75

    def test_spirit_multiplier(self):
        base, _tb, _e = _isd_main_deck_base(_card(ctype=_MON | TYPE_SPIRIT), [_card()])
        self.assertAlmostEqual(base, 8.0)  # 10 × 0.80

    def test_spirit_and_flip_compound(self):
        # 乘法叠乘：10 × 0.80 × 0.75 = 6.0（acc.md：同时满足取更严折扣链）
        base, _tb, _e = _isd_main_deck_base(
            _card(ctype=_MON | TYPE_SPIRIT | TYPE_FLIP), [_card()])
        self.assertAlmostEqual(base, 6.0)

    def test_tuner_bonus_needs_three_synchro(self):
        tuner = _card(ctype=_MON | TYPE_TUNER, cid=1)
        syn = lambda i: Card(cid=10 + i, cname=f'同调{i}', ctype=TYPE_MONSTER | TYPE_SYNCHRO, clevel=6)
        base_2, _tb, _e = _isd_main_deck_base(tuner, [tuner, syn(1), syn(2)])
        self.assertAlmostEqual(base_2, 10.0)  # 同调不足3 → 无加成
        base_3, _tb, _e = _isd_main_deck_base(tuner, [tuner, syn(1), syn(2), syn(3)])
        self.assertAlmostEqual(base_3, 10.5)  # 同调≥3 → +0.5


if __name__ == '__main__':
    unittest.main()
