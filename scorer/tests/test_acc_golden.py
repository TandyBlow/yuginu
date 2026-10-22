#!/usr/bin/env python3
"""ACC 金值测试——锁定跨卡种锚点卡的 ISD/SEARCH/COND/DDA/ACC 五值，防 acc 回归。

背景：2026-10-02 acc 包重构（行为不变清理 + ISD 规则表化）时建立本文件。
锚点卡覆盖：通常/效果/仪式/融合/同调/超量/链接/灵摆/魔法/反击陷阱/通常陷阱。
基线卡组：decks/_regression_coverage.ydk（26 种 type 值的跨卡种覆盖卡组）。

值来源：scorer/regression/dims_baselines/_regression_coverage.json（2026-10-02，
含 ISD_ED clamp 修复——此前额外怪兽 ISD 可达 15.9 越界）。
校准裁决导致目标值变化时，必须显式更新此处并在注释记录依据，禁止静默改值。

运行：python -m unittest scorer.tests.test_acc_golden（仓库根目录）
"""
import os
import sys
import unittest

_sys_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, _sys_dir)

from database.card_db import CardDatabase
from parser.text_parser import segment_card
from scoring.acc import calculate_acc

_ROOT = os.path.abspath(os.path.join(_sys_dir, '..'))
_db = None
_deck = None

# (卡名, ACC, ISD, SEARCH, COND, DDA) — 值与 scorer.regression dims 基线一致
GOLDEN = [
    ("骷髅寺院", 7.5, 6.459, 10, 10, 2.608695652173913),  # 通常怪兽
    ("召唤兽 俄刻阿诺斯", 8.4, 10, 10, 9.5, 2.608695652173913),  # 融合（ISD clamp 修复后=10）
    ("No.104 假面魔蹈士 闪光", 8.5, 10, 10, 10, 2.608695652173913),  # 超量
    ("奥特玛雅·卓尔金", 7.0, 5.0, 10, 10, 2.608695652173913),  # 同调
    ("解码语者", 6.6, 3.6615, 10, 10, 2.608695652173913),  # 链接
    ("异色眼重力龙", 5.6, 1, 10, 8.7, 2.608695652173913),  # 仪式
    ("娱乐伙伴 铜锣野猫", 8.4, 9.5, 10, 10, 2.608695652173913),  # 灵摆
    ("侵食细胞「A」", 8.2, 10, 10, 10, 0.9130434782608696),  # 通常魔法
    ("攻击无力化", 7.9, 9.0, 10, 10, 0.9130434782608696),  # 反击陷阱
    ("恶魔的骰子", 7.3, 7.0, 10, 10, 0.9130434782608696),  # 通常陷阱
    ("地狱的门番 伊尔·布拉德", 6.9, 5.112, 10, 9.35, 2.608695652173913),  # 上级效果怪兽
    ("龙王之圣刻印", 7.0, 5.112, 10, 9.5, 2.608695652173913),  # 效果怪兽
]


def _get_db():
    global _db
    if _db is None:
        _db = CardDatabase(os.path.join(_sys_dir, 'cards.cdb'),
                           os.path.join(_ROOT, 'strings.conf'))
    return _db


def _get_deck():
    """覆盖卡组（解析后）。全部锚点在同一卡组上下文中评分，保证可复现。"""
    global _deck
    if _deck is None:
        deck_path = os.path.join(_ROOT, 'decks', '_regression_coverage.ydk')
        _deck = [segment_card(c) for c in _get_db().load_deck(deck_path)]
    return _deck


class TestAccGolden(unittest.TestCase):
    """跨卡种 ACC 锚点：五维逐值锁定（浮点全精度）。"""

    def test_golden_values(self):
        from scoring.acc import (_calculate_isd, _calculate_searchability,
                                 _calculate_conditions, _calculate_dda)
        deck = _get_deck()
        by_name = {c.cname: c for c in deck}
        for name, acc, isd, search, cond, dda in GOLDEN:
            card = by_name.get(name)
            self.assertIsNotNone(card, f"锚点卡不在覆盖卡组中: {name}")
            with self.subTest(card=name):
                self.assertEqual(calculate_acc(card, deck), acc)
                self.assertEqual(_calculate_isd(card, deck), isd)
                self.assertEqual(_calculate_searchability(card, deck), search)
                self.assertEqual(_calculate_conditions(card, deck), cond)
                self.assertEqual(_calculate_dda(card, deck), dda)

    def test_acc_bounds(self):
        """ACC/ISD 必须落在 [0,10]/[1,10] 标尺内（ISD_ED clamp 回归防线）。"""
        from scoring.acc import _calculate_isd
        deck = _get_deck()
        for card in deck:
            with self.subTest(card=card.cname):
                a = calculate_acc(card, deck)
                i = _calculate_isd(card, deck)
                self.assertGreaterEqual(a, 0.0)
                self.assertLessEqual(a, 10.0)
                self.assertGreaterEqual(i, 1.0)
                self.assertLessEqual(i, 10.0)


if __name__ == '__main__':
    unittest.main()
