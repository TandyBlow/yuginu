#!/usr/bin/env python3
"""ICP 金值冒烟测试——锁定单卡基准分与烧血档位边界，防链模型回归。

背景：2026-08-16 链模型重写（3f61ba9）随旧累加器一并丢失了 P52-FIX-2
烧血分段缩放，因无金值测试而长期未被发现（烧血一律按旧固定 0.5 计值）。
本文件锁定已核实的单卡 ICP 值；校准裁决导致目标值变化时，必须显式更新
此处并在注释中记录变更依据，禁止静默改值。

运行：pytest scorer/tests/test_icp_golden.py（仓库根目录）
"""
import os
import sys
import unittest

_sys_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, _sys_dir)

from database.card_db import CardDatabase
from parser.text_parser import segment_card
from scoring.icp import calculate_icp
from probability_tables import lookup_lp_damage_base

_ROOT = os.path.abspath(os.path.join(_sys_dir, '..'))
_db = None


def _get_db():
    global _db
    if _db is None:
        _db = CardDatabase(os.path.join(_sys_dir, 'cards.cdb'),
                           os.path.join(_ROOT, 'strings.conf'))
    return _db


def _icp(name):
    card = _get_db().get_card_by_name(name)
    assert card is not None, f"金值测试卡不存在: {name}"
    return calculate_icp(segment_card(card), None)


class TestLpDamageTierLookup(unittest.TestCase):
    """P52-FIX-2 档位边界（icp.md §3.2.2，表 probability_tables/threshold_estimates.py）"""

    def test_boundaries(self):
        cases = {
            0: 0.18, 100: 0.18, 499: 0.18,
            500: 0.30, 999: 0.30,
            1000: 0.50, 1999: 0.50,
            2000: 0.80, 3999: 0.80,
            4000: 1.0, 4999: 1.0,
            5000: 1.2, 9000: 1.2,
        }
        for damage, expected in cases.items():
            self.assertEqual(lookup_lp_damage_base(damage), expected,
                             f"{damage} 伤害应落在 {expected} 档")

    def test_fallback(self):
        # 负值/异常输入按最低档，不抛异常
        self.assertEqual(lookup_lp_damage_base(-100), 0.18)


class TestGoldenIcp(unittest.TestCase):
    """单卡金值（2026-10-02 实测锁定，无卡组上下文 deck=None）"""

    def test_draw_quantity_folded(self):
        # 强欲之壶：抽2张，DRAW_PURE 提取时折叠数量（2.5×2=5.0），频率 ONE_TIME_USE×1.0
        self.assertEqual(_icp("强欲之壶"), 5.0)

    def test_burn_500_tier(self):
        # 火球：500 伤害 → 0.30 档（修复前为旧固定 0.5——P52-FIX-2 丢失的实锤卡）
        self.assertEqual(_icp("火球"), 0.3)

    def test_mass_destroy_flat(self):
        # 雷击：DESTROY_MASS 设计为扁平 3.5（P48，quantity=3 仅为期望值元数据，不乘）
        self.assertEqual(_icp("雷击"), 3.5)

    def test_cond_factor_equip(self):
        # 恶魔之斧：装备魔法的低触发条件因子路径
        self.assertEqual(_icp("恶魔之斧"), 0.8)

    def test_vanilla_body_only(self):
        # 青眼白龙：无效果怪兽，纯身板路径（攻防归一化/5，压 [0,2]）
        self.assertEqual(_icp("青眼白龙"), 1.0)


class TestQuantityFoldGolden(unittest.TestCase):
    """2026-10-02 quantity 折叠恢复（Group A/B）家族代表——解析出的数量折进 base"""
    # 原则：解析出的具体数量折算；占位估计（"全部"→3 等）不折，P48 扁平口径。

    def test_mill_folded(self):
        # 黑蝎：MILL_OPPONENT_DECK 1.8×2=3.6（洗2张与1张不再同分）
        self.assertEqual(_icp("黑蝎-拆除陷阱的克里夫"), 5.5)

    def test_multi_attack_folded(self):
        # 羽翼散射：MULTI_ATTACK 1.5×3=4.5（可攻击2/3次不再同分）
        self.assertEqual(_icp("羽翼散射"), 6.4)

    def test_recover_marginal_p19(self):
        # 白骨烤王：RECOVER_TO_HAND 1.5×2 走 P19 边际递减（链模型接线）
        self.assertEqual(_icp("白骨烤王"), 4.0)

    def test_draw_estimate_folded(self):
        # 水晶阵·潜能：DRAW_PURE A2b 兜底点 2.5×2（"抽出同调数量"估计张数）
        self.assertEqual(_icp("水晶阵·潜能"), 8.6)


if __name__ == "__main__":
    unittest.main()
