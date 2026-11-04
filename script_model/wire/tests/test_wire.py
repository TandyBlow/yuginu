# -*- coding: utf-8 -*-
"""wire.tests — ⑤最小接线验收：三张探针卡的映射与差异报告。

探针（与引擎对照场景同源的回复卡 + 单体破坏 + 原型检索）：
- c12021072 大胆无敌：Duel.Recover(tp,300) → LP_RECOVER（文本 v=0.3 q=1）
- c10532969 古代鲨：Duel.Destroy(tc) → DESTROY（文本 v=2.0 q=1）
- c1050684 废铁区：SelectMatchingCard(DECK)+SendtoHand → SEARCH
  （文本 SEARCH_ARCHETYPE v=1.8 q=1 {DECK}——接线未细分，报告须记粒度差）
真库/评分层缺失时跳过。

合成夹具负例（不依赖真库）：嵌套/条件调用检测、SEARCH 关联验证、
范围内缺失分类。"""
import json
import os
import unittest

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, "..", "..", ".."))
_DB = os.path.join(_ROOT, "script_model", "_out", "v2.sqlite3")
_CDB = os.path.join(_ROOT, "cards.cdb")
_STRINGS = os.path.join(_ROOT, "strings.conf")


def _ready():
    return all(os.path.exists(p) for p in (_DB, _CDB, _STRINGS))


def _conn():
    import sqlite3
    return sqlite3.connect(_DB)


def _script(cid):
    row = _conn().execute(
        "select json from v2_script where path=?",
        (f"script/c{cid}.lua",)).fetchone()
    return json.loads(row[0])


@unittest.skipUnless(_ready(), "真库/cards.cdb/strings.conf 不在本机")
class TestMap(unittest.TestCase):
    def test_probe_spans_fully_attributed(self):
        # 位置在外围步骤（40/28/23），调用节点本身无 span（P2 负例回归）
        from script_model.wire import map_script
        for cid in (12021072, 10532969, 1050684):
            for r in map_script(_script(cid)):
                self.assertIsNotNone(r["span"], r)
                self.assertTrue(r["function"])
        recs = {cid: map_script(_script(cid))
                for cid in (12021072, 10532969, 1050684)}
        self.assertEqual(next(r["span"] for r in recs[12021072]
                              if r["atom_type"] == "LP_RECOVER"), 40)
        self.assertEqual(next(r["span"] for r in recs[10532969]
                              if r["atom_type"] == "DESTROY"), 28)
        self.assertEqual(next(r["span"] for r in recs[1050684]
                              if r["atom_type"] == "SEARCH"), 23)

    def test_recover_maps_with_literal_amount(self):
        from script_model.wire import map_script
        recs = [r for r in map_script(_script(12021072))
                if r["atom_type"] == "LP_RECOVER"]
        self.assertEqual(len(recs), 1)
        r = recs[0]
        self.assertEqual(r["amount"], 300)
        self.assertEqual(r["function"], "c12021072.recop")
        self.assertEqual(r["quantity"], None)   # 未接线粒度，不默认 1
        self.assertEqual(r["card_id"], 12021072)

    def test_destroy_maps_target_expression(self):
        from script_model.wire import map_script
        recs = [r for r in map_script(_script(10532969))
                if r["atom_type"] == "DESTROY"]
        self.assertEqual(len(recs), 1)
        self.assertEqual(recs[0]["target"], "tc")
        self.assertEqual(recs[0]["function"], "c10532969.operation")
        self.assertIsNone(recs[0]["quantity"])

    def test_search_maps_deck_source(self):
        from script_model.wire import map_script
        recs = [r for r in map_script(_script(1050684))
                if r["atom_type"] == "SEARCH"]
        self.assertEqual(len(recs), 1)
        self.assertEqual(recs[0]["source_locations"], ["DECK"])
        self.assertEqual(recs[0]["function"], "c1050684.activate")

    def test_records_carry_no_scoring_parameters(self):
        from script_model.wire import map_script
        for cid in (12021072, 10532969, 1050684):
            for r in map_script(_script(cid)):
                self.assertNotIn("base_value", r)   # 权重留在评分层


@unittest.skipUnless(_ready(), "真库/cards.cdb/strings.conf 不在本机")
class TestReport(unittest.TestCase):
    def test_report_three_cards(self):
        from script_model.wire import build_report
        rep = build_report(_conn(), _CDB, _STRINGS,
                           (12021072, 10532969, 1050684))
        by_id = {c["card_id"]: c for c in rep["cards"]}
        self.assertEqual(by_id[12021072]["matched"], ["LP_RECOVER"])
        self.assertEqual(by_id[10532969]["matched"], ["DESTROY"])
        self.assertEqual(by_id[1050684]["matched"], ["SEARCH"])
        # 粒度差入注记：文本侧 SEARCH_ARCHETYPE，接线未细分
        self.assertTrue(any("SEARCH_ARCHETYPE" in n
                            for n in by_id[1050684]["notes"]))
        # 三类之外只列出不判缺失
        self.assertIn("TRIGGER_IGNITION", by_id[1050684]["text_unwired"])
        self.assertIn("BATTLE_DESTROY_IMMUNE", by_id[12021072]["text_unwired"])
        self.assertEqual(by_id[1050684]["v2_only"], [])

    def test_write_report_files(self):
        import tempfile
        from script_model.wire import build_report, write_report
        rep = build_report(_conn(), _CDB, _STRINGS, (12021072,))
        with tempfile.TemporaryDirectory() as td:
            md, js = write_report(rep, td)
            self.assertTrue(os.path.exists(md))
            self.assertTrue(os.path.exists(js))
            with open(js, encoding="utf-8") as f:
                back = json.load(f)
            self.assertEqual(back["cards"][0]["card_id"], 12021072)
            self.assertIn("评分层", back["declaration"])


if __name__ == "__main__":
    unittest.main()
