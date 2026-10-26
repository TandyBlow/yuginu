# -*- coding: utf-8 -*-
"""step-3 生产边界负例：结构损坏 vs 合法三态、身份闸、统计隔离与分账。

被审查的三类缺陷在此锁住：
- 槽内原始 null/标量/无标签映射、坏 ConstRef 均须脚本级拒收（不得降级
  成 missing 或 non_literal）；显式 Lit(nil) 仍是 non_literal。
- 全部行（含无维族）先过身份闸：site 指针形态、词法 function、可解析。
- 合法缺参只计 states.missing，不得进入 non_const_nodes；坏脚本零行且
  零成功统计，健康脚本继续。
"""
import contextlib
import io
import json
import os
import tempfile
import unittest
from unittest.mock import patch

from .export_fixtures import _make_db, _step
from .test_export_sem import _op
from .test_semantics_actions import const, duel, lit, name, prep


def _states(script, atom_type):
    from script_model.wire.actions import dimension_states
    row = next(r for r in prep(script) if r["atom_type"] == atom_type)
    return dimension_states(script, row["site"], atom_type)


class Harness(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def run_cards(self, scripts, override=None, tag="a"):
        db = os.path.join(self.tmp.name, f"{tag}.sqlite3")
        out = os.path.join(self.tmp.name, f"{tag}-out")
        _make_db(db, [(s["source"]["path"], "card", "complete", "a" * 64,
                       json.dumps(s)) for s in scripts])
        from script_model.wire import actions_run
        from script_model.wire.gate import DEFAULT_BUILD_ZIP_HASH
        patcher = patch.object(actions_run, "_records", return_value=override) \
            if override is not None else contextlib.nullcontext()
        with patcher, contextlib.redirect_stdout(io.StringIO()):
            code, _ = actions_run.run_actions(db, out,
                                              expect_zip=DEFAULT_BUILD_ZIP_HASH)
        with open(os.path.join(out, "semantics-actions.jsonl"),
                  encoding="utf-8") as stream:
            rows = [json.loads(line) for line in stream.read().splitlines()]
        with open(os.path.join(out, "semantics-actions-coverage.json"),
                  encoding="utf-8") as stream:
            coverage = json.load(stream)
        return code, rows, coverage

    def assert_slot_closed(self, slot):
        st = slot["states"]
        self.assertEqual(sum(st.values()), slot["rows"])
        self.assertEqual(sum(slot["const_names"].values()), st["const"])
        self.assertEqual(sum(slot["non_const_nodes"].values()),
                         st["non_literal"])


class MalformedArgTests(Harness):
    BAD = (("raw_null", None), ("raw_number", 17),
           ("raw_string", "POS_FACEUP"), ("untagged", {}),
           ("node_not_str", {"node": 1}), ("node_empty", {"node": ""}),
           ("constref_no_name", {"node": "ConstRef"}),
           ("constref_empty_name", {"node": "ConstRef", "name": ""}))

    def test_bad_args_are_script_errors(self):
        for label, bad in self.BAD:
            with self.subTest(label):
                script = _op(1, _step(duel("Remove", name("g"), bad)))
                code, rows, cov = self.run_cards([script], tag=label)
                self.assertEqual((code, rows), (1, []))
                self.assertEqual(len(cov["errors"]), 1)
                self.assertEqual(cov["errors"][0]["path"],
                                 "script/c1.lua")
                self.assertIn("ValueError", cov["errors"][0]["error"])
                self.assertEqual((cov["rows"], cov["by_family"],
                                  cov["dimension_instances"]), (0, {}, 0))

    def test_legal_tri_state_controls(self):
        script = _op(1, _step(duel("Remove", name("g"),
                                   const("POS_FACEUP"))),
                     _step(duel("Remove", name("g"), lit(None))),
                     _step(duel("Remove", name("g"))))
        code, rows, cov = self.run_cards([script])
        self.assertEqual(code, 0)
        self.assertEqual([r["dimensions"]["position"]["lit"] for r in rows],
                         ["const", "non_literal", "missing"])
        slot = cov["dimensions"]["BANISH"]["position"]
        self.assertEqual(slot["const_names"], {"POS_FACEUP": 1})
        self.assertEqual(slot["non_const_nodes"], {"Lit": 1})
        self.assertEqual(slot["states"], {"const": 1, "non_literal": 1,
                                          "missing": 1})
        self.assert_slot_closed(slot)

    def test_damaged_constref_in_legal_call_host(self):
        # 合法 Call 宿主 + 损坏实参：撤掉 name 守卫本用例必红
        script = _op(1, _step(duel("Remove", name("g"),
                                   {"node": "ConstRef", "name": ""})))
        with self.assertRaises(ValueError):
            _states(script, "BANISH")
        script_ok = _op(2, _step(duel("Remove", name("g"),
                                      const("POS_FACEUP"))))
        states, kinds = _states(script_ok, "BANISH")
        self.assertEqual(kinds["position"], "ConstRef")


class IdentityGateTests(Harness):
    def test_bad_site_on_no_dimension_row(self):
        script = _op(1, _step(duel("Destroy", name("g"))))
        for label, site, token in (
                ("null", None, "record_without_site"),
                ("bad_ptr", "/functions/c1.op/body/body/9/expr", "IndexError"),
                ("fn_mismatch", "/functions/c1.tgop/body/body/0/expr",
                 "site_function_mismatch")):
            with self.subTest(label):
                record = {"atom_type": "DESTROY", "function": "c1.op",
                          "site": site, "span": 5}
                code, rows, cov = self.run_cards([script],
                                                 override=[record],
                                                 tag=label)
                self.assertEqual((code, rows), (1, []))
                self.assertIn(token, cov["errors"][0]["error"])

    def test_valid_no_dimension_row_passes(self):
        script = _op(1, _step(duel("Destroy", name("g"))))
        code, rows, cov = self.run_cards([script])
        self.assertEqual((code, len(rows)), (0, 1))
        self.assertEqual((rows[0]["applicable"], rows[0]["dimensions"]),
                         (False, {}))
        self.assertEqual(cov["errors"], [])


class AccountingIsolationTests(Harness):
    def test_missing_never_enters_non_const_nodes(self):
        script = _op(1, _step(duel("Remove", name("g"))))
        code, _rows, cov = self.run_cards([script])
        self.assertEqual(code, 0)
        slot = cov["dimensions"]["BANISH"]["position"]
        self.assertEqual((slot["states"]["missing"],
                          slot["const_names"], slot["non_const_nodes"]),
                         (1, {}, {}))
        self.assert_slot_closed(slot)

    def test_second_record_error_leaves_no_stats(self):
        healthy = _op(1, _step(duel("Destroy", name("g"))),
                      _step(duel("SendtoHand", name("g"), lit(0))))
        bad = _op(2, _step(duel("Remove", name("g"), const("POS_FACEUP")),
                           span=5),
                  _step(duel("Remove", name("g"),
                             {"node": "ConstRef", "name": ""}), span=6))
        code, rows, cov = self.run_cards([healthy, bad])
        self.assertEqual(code, 1)
        self.assertEqual([r["path"] for r in rows],
                         ["script/c1.lua"] * len(rows))
        self.assertEqual(cov["by_family"], {"DESTROY": 1, "SEARCH": 1,
                                            "SEND_TO_HAND": 1})
        self.assertNotIn("BANISH", cov["dimensions"])
        self.assertNotIn("BANISH", cov["by_family"])
        self.assertEqual(cov["dimension_instances"], 0)
        self.assertEqual([e["path"] for e in cov["errors"]],
                         ["script/c2.lua"])
        self.assertIn("constref_without_name", cov["errors"][0]["error"])


if __name__ == "__main__":
    unittest.main()
