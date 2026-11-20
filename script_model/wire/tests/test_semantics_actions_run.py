# -*- coding: utf-8 -*-
"""step-3 驱动：全链路正例、按 path 卡内注入隔离、双跑确定性、输入闸门。"""
import json
import os
import tempfile
import unittest
from unittest.mock import patch

from .export_fixtures import _make_db, _step
from .test_export_sem import TP, _fn, _op
from .test_semantics_actions import const, duel, lit, name


def _card_set():
    deck = _op(1, _step(duel("SendtoDeck", name("g"), name("tp"),
                             const("SEQ_DECKTOP"), const("REASON_EFFECT"))))
    banish = _op(2, _step(duel("Remove", name("g"), lit(1),
                               const("REASON_EFFECT"))),
                 _step(duel("Remove", name("g"), const("POS_FACEUP"),
                            const("REASON_EFFECT"))))
    summon = _op(3, _step(duel("SpecialSummonStep", name("c"),
                               const("SUMMON_TYPE_RITUAL"), name("tp"),
                               name("tc"), lit(False), lit(False))),
                 _step(duel("SpecialSummonComplete")))
    plain = _op(4, _step(duel("Destroy", name("g"))),
                _step(duel("SendtoHand", name("g"), lit(0))))
    return [deck, banish, summon, plain]


class RunTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.tmp.name, "v2.sqlite3")
        self.out = os.path.join(self.tmp.name, "out")

    def _run(self, scripts, sem=None):
        _make_db(self.db, [(s["source"]["path"], "card", "complete",
                            "a" * 64, json.dumps(s)) for s in scripts])
        from ..actions_run import run_actions
        from ..gate import DEFAULT_BUILD_ZIP_HASH
        return run_actions(self.db, self.out,
                           expect_zip=DEFAULT_BUILD_ZIP_HASH)

    def _json(self, name):
        with open(os.path.join(self.out, name), encoding="utf-8") as f:
            return json.load(f) if name.endswith(".json") else \
                [json.loads(line) for line in f]

    def test_full_chain_and_coverage(self):
        self.assertEqual(self._run(_card_set()), (0, None))
        rows = self._json("semantics-actions.jsonl")
        self.assertEqual(len(rows), 8)
        by = {(r["atom_type"], r["site"]) for r in rows}
        self.assertEqual(len(by), 8)  # SEARCH/SEND_TO_HAND 同 site 双行保留
        deck = next(r for r in rows if r["atom_type"] == "SEND_TO_DECK")
        self.assertEqual(deck["dimensions"]["sequence"]["value"],
                         "SEQ_DECKTOP")
        self.assertTrue(deck["applicable"])
        destroy = next(r for r in rows if r["atom_type"] == "DESTROY")
        self.assertEqual((destroy["applicable"], destroy["dimensions"]),
                         (False, {}))
        banish_rows = [r for r in rows if r["atom_type"] == "BANISH"]
        self.assertEqual([r["dimensions"]["position"]["lit"]
                          for r in banish_rows], ["non_literal", "const"])
        cov = self._json("semantics-actions-coverage.json")
        self.assertEqual(cov["key_check"], {
            "records": 8, "unique_path_site_atom": 8, "applicable": 4,
            "not_applicable": 4})
        self.assertEqual(cov["dimension_instances"], 5)
        st = cov["dimensions"]["BANISH"]["position"]["states"]
        self.assertEqual((st["const"], st["non_literal"], st["missing"]),
                         (1, 1, 0))
        nc = cov["dimensions"]["BANISH"]["position"]["non_const_nodes"]
        self.assertEqual(nc, {"Lit": 1})
        self.assertEqual(cov["dimensions"]["SEND_TO_DECK"]["sequence"]
                         ["const_names"], {"SEQ_DECKTOP": 1})
        self.assertEqual(cov["errors"], [])

    def test_atomic_injection_by_path(self):
        cards = _card_set()
        _make_db(self.db, [(s["source"]["path"], "card", "complete",
                            "a" * 64, json.dumps(s)) for s in cards])
        from .. import actions_run
        from ..actions_run import run_actions
        from ..gate import DEFAULT_BUILD_ZIP_HASH
        real, seen = actions_run.dimension_states, []

        def flaky(script, site, atom_type):
            if "c2.op" in site:
                seen.append(site)
                if len(seen) == 2:  # 坏卡卡内第二条记录才失败
                    raise RuntimeError("injected_second_record")
            return real(script, site, atom_type)

        with patch.object(actions_run, "dimension_states", flaky):
            code, _ = run_actions(self.db, self.out,
                                  expect_zip=DEFAULT_BUILD_ZIP_HASH)
        self.assertEqual(code, 1)
        self.assertEqual(len(seen), 2)
        rows = self._json("semantics-actions.jsonl")
        self.assertTrue(rows and all(r["path"] != "script/c2.lua"
                                     for r in rows))
        cov = self._json("semantics-actions-coverage.json")
        self.assertNotIn("BANISH", cov["by_family"])
        self.assertNotIn("BANISH", cov["dimensions"])
        self.assertEqual(cov["errors"], [
            {"path": "script/c2.lua",
             "error": "RuntimeError: injected_second_record"}])

    def test_determinism_and_gate(self):
        a, b = self.out, os.path.join(self.tmp.name, "out2")
        self.assertEqual(self._run(_card_set()), (0, None))
        first = open(os.path.join(self.out, "semantics-actions.jsonl"),
                     encoding="utf-8").read()
        cards = _card_set()
        _make_db(self.db, [(s["source"]["path"], "card", "complete",
                            "a" * 64, json.dumps(s)) for s in cards])
        from ..actions_run import run_actions
        from ..gate import DEFAULT_BUILD_ZIP_HASH
        run_actions(self.db, b, expect_zip=DEFAULT_BUILD_ZIP_HASH)
        self.assertEqual(first, open(os.path.join(b,
                        "semantics-actions.jsonl"),
                        encoding="utf-8").read())
        code, reason = run_actions(self.db, self.out, expect_zip="wrong")
        self.assertEqual((code, reason), (2, "build_zip_hash_mismatch"))


if __name__ == "__main__":
    unittest.main()
