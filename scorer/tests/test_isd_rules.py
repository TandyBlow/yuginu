#!/usr/bin/env python3
"""ISD 规则表测试——执行器语义 / 表结构自检 / 规则中性锁定。

三层防线：
1. 执行器语义：对桩规则表验证 add/mul/max_pos/replace/replace_pos/custom 六种
   应用方式的精确算术（防止执行器被改坏）。
2. 表结构自检：kind 合法、名字唯一、19 条规则顺序锁定——顺序即行为，
   任何重排都是行为变更，必须先跑 score_regression.py diff 并在此处同步改序。
3. 规则中性：裸卡（Lv4 通常效果怪兽，无效果文本）上逐条单开规则，
   17 条应保持 base 不变；grave_vulnerability / low_value_discount 两条
   本就对裸卡生效，锁定其期望值。

运行：python -m unittest scorer.tests.test_isd_rules（仓库根目录）
"""
import os
import sys
import unittest

_sys_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, _sys_dir)

from database.card_db import TYPE_MONSTER, TYPE_EFFECT
from model.card import Card
import scoring.acc._isd_rules as isd_rules
from scoring.acc._isd_rules import apply_isd_rules, ISD_RULES

_ALLOWED_KINDS = {"add", "mul", "max_pos", "replace", "replace_pos", "custom"}

# 顺序锁定：与 _isd_rules.py 的 ISD_RULES 逐一对应。重排规则必须同步改这里。
EXPECTED_ORDER = [
    "ritual_independent_formula", "token_closed_loop", "gemini_dual_state",
    "union_equip_state_vul", "trap_monster_dual_type", "toon_multiplier",
    "use_restriction_xyz_exempt", "xyz_change_path", "grave_vulnerability",
    "counter_atk", "synchro_combinations", "banished_multi_step",
    "pendulum_dual_path", "field_slot_conflict", "conditional_cost",
    "self_destruct_discount", "low_value_discount", "two_stage_gy_banish",
    "event_driven",
]

# 裸卡上应中性的规则（重命名/增删规则时同步维护此表）
NEUTRAL_RULES = [
    "ritual_independent_formula", "token_closed_loop", "gemini_dual_state",
    "union_equip_state_vul", "trap_monster_dual_type", "toon_multiplier",
    "use_restriction_xyz_exempt", "xyz_change_path", "counter_atk",
    "synchro_combinations", "banished_multi_step", "pendulum_dual_path",
    "field_slot_conflict", "conditional_cost", "self_destruct_discount",
    "two_stage_gy_banish", "event_driven",
]


def _bare_card():
    return Card(cid=999999, cname='裸测试卡', ctype=TYPE_MONSTER | TYPE_EFFECT, clevel=4)


class TestTableIntegrity(unittest.TestCase):
    """表结构自检：kind 合法、名字唯一、顺序锁定。"""

    def test_kinds_valid_and_names_unique(self):
        names = [n for n, _k, _f in ISD_RULES]
        for name, kind, _fn in ISD_RULES:
            self.assertIn(kind, _ALLOWED_KINDS, f"规则 {name} kind 非法: {kind}")
        self.assertEqual(len(names), len(set(names)), "规则名重复")

    def test_order_locked(self):
        self.assertEqual([n for n, _k, _f in ISD_RULES], EXPECTED_ORDER,
                         "ISD 规则表顺序被改动——顺序即行为，须过 score_regression 验证并同步本表")


class TestExecutorSemantics(unittest.TestCase):
    """对桩规则表验证执行器六种应用方式的精确算术。"""

    def _run(self, stubs, base=10.0):
        card, deck = _bare_card(), [_bare_card()]
        original = isd_rules.ISD_RULES
        isd_rules.ISD_RULES = stubs
        try:
            return apply_isd_rules(card, deck, base, 10.0, 0.0)
        finally:
            isd_rules.ISD_RULES = original

    def test_add(self):
        self.assertAlmostEqual(self._run([("a", "add", lambda c, d: 2.5)]), 12.5)

    def test_mul(self):
        self.assertAlmostEqual(self._run([("m", "mul", lambda c, d: 0.5)]), 5.0)

    def test_max_pos(self):
        f = lambda c, d: 15.0
        self.assertAlmostEqual(self._run([("x", "max_pos", f)]), 15.0)
        self.assertAlmostEqual(self._run([("x", "max_pos", lambda c, d: 3.0)]), 10.0)
        self.assertAlmostEqual(self._run([("x", "max_pos", lambda c, d: 0.0)]), 10.0)

    def test_replace_and_replace_pos(self):
        self.assertAlmostEqual(self._run([("r", "replace", lambda c, d: 7.0)]), 7.0)
        self.assertAlmostEqual(self._run([("r", "replace_pos", lambda c, d: 3.0)]), 3.0)
        self.assertAlmostEqual(self._run([("r", "replace_pos", lambda c, d: 0.0)]), 10.0)

    def test_custom_receives_tribute_tuple(self):
        seen = {}

        def fn(card, deck, base, tribute_base, ease_val):
            seen.update(base=base, tribute_base=tribute_base, ease_val=ease_val)
            return base + tribute_base * 0 + ease_val

        self.assertAlmostEqual(self._run([("c", "custom", fn)], base=6.0), 6.0)
        self.assertEqual(seen, {"base": 6.0, "tribute_base": 10.0, "ease_val": 0.0})

    def test_multiple_rules_apply_in_order(self):
        stubs = [("a", "add", lambda c, d: 1.0), ("m", "mul", lambda c, d: 2.0)]
        self.assertAlmostEqual(self._run(stubs), 22.0)  # (10+1)*2，顺序敏感


class TestRuleNeutrality(unittest.TestCase):
    """裸卡上逐条单开规则：17 条中性，2 条特殊行为锁定。"""

    def _apply_single(self, name):
        card, deck = _bare_card(), [_bare_card()]
        entry = next(e for e in ISD_RULES if e[0] == name)
        original = isd_rules.ISD_RULES
        isd_rules.ISD_RULES = [entry]
        try:
            return apply_isd_rules(card, deck, 10.0, 10.0, 0.0)
        finally:
            isd_rules.ISD_RULES = original

    def test_neutral_rules_keep_base(self):
        for name in NEUTRAL_RULES:
            with self.subTest(rule=name):
                self.assertAlmostEqual(self._apply_single(name), 10.0)

    def test_grave_vulnerability_bare_card_value(self):
        # 裸 Lv4 通常怪兽：grave_vulnerability_bonus 本就返回负值（既有行为）
        self.assertAlmostEqual(self._apply_single("grave_vulnerability"), 8.612)

    def test_low_value_discount_matches_icp_formula(self):
        # low_value = base × (0.5 + 0.5 × icp_raw)，icp_raw 带 ICP_RAW_FLOOR 下限
        from scoring.icp import calculate_icp, icp_to_raw
        from probability_tables import ICP_RAW_FLOOR
        card, deck = _bare_card(), [_bare_card()]
        icp_raw = max(icp_to_raw(calculate_icp(card, deck)), ICP_RAW_FLOOR)
        expected = 10.0 * (0.5 + 0.5 * (icp_raw / 1.0))
        self.assertAlmostEqual(self._apply_single("low_value_discount"), expected)


if __name__ == '__main__':
    unittest.main()
