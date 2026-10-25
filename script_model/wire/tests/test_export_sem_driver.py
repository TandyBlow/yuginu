# -*- coding: utf-8 -*-
"""S4 v7 驱动级：双路线产物、注入隔离、池计数锁、摘要分账。"""
import json
import os
import tempfile
import unittest
from unittest.mock import patch

from .export_fixtures import _card, _make_db, _step
from .test_export_sem import TP, _duel, _fn, _op

class DriverTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.tmp.name, "v2.sqlite3")
        self.out = os.path.join(self.tmp.name, "out")

    def _run(self, scripts, sem):
        rows = [(s["source"]["path"], "card", "complete", "a" * 64,
                 json.dumps(s)) for s in scripts]
        _make_db(self.db, rows)
        from ..export import DEFAULT_BUILD_ZIP_HASH, run_export
        return run_export(self.db, self.out,
                          expect_zip=DEFAULT_BUILD_ZIP_HASH, sem=sem)

    def _json(self, name):
        p = os.path.join(self.out, name)
        if not os.path.exists(p):
            return None
        with open(p, encoding="utf-8") as f:            return json.load(f) if name.endswith(".json") else \
                [json.loads(line) for line in f]

    def test_sem_false_path_unchanged(self):
        self.assertEqual(self._run([_op(4, _step(_duel("Destroy", TP)))],
                                   sem=False), (0, None))
        self.assertIsNone(self._json("guards.jsonl"))
        self.assertNotIn("semantics_summary", self._json("coverage.json"))
        run = self._json("run.json")
        self.assertNotIn("schema", run)
        self.assertNotIn("sem", run)

    def test_sem_true_and_error_card_quarantine(self):
        good = _op(5, _step(_duel("Destroy", TP)))
        self.assertEqual(self._run([good], sem=True), (0, None))
        atoms = self._json("atoms.jsonl")
        self.assertIn("guards", atoms[0])
        sm = self._json("coverage.json")["semantics_summary"]
        self.assertEqual((sm["semantic_error_cards"], sm["s1"]["by_status"],
                          sm["s2"]["by_origin"]), (0, {"attributed": 1},
                                                   {"handler_param": 1}))
        run = self._json("run.json")
        self.assertEqual((run["schema"], run["sem"]), ("v7", True))
        # 注入：第二卡语义装配失败 → 整卡零提交、健康卡继续、计数不污染
        bad = _op(6, _step(_duel("Destroy", TP)))
        _make_db(self.db, [(s["source"]["path"], "card", "complete",
                            "a" * 64, json.dumps(s))
                           for s in (good, bad)])
        from .. import export_sem
        from ..export import DEFAULT_BUILD_ZIP_HASH, run_export
        real, calls = export_sem.enrich, []

        def flaky(script, atoms, groups, path):
            calls.append(path)
            if len(calls) == 2:
                raise RuntimeError("injected_sem_failure")
            return real(script, atoms, groups, path)

        with patch.object(export_sem, "enrich", flaky):
            code, _ = run_export(self.db, self.out,
                                 expect_zip=DEFAULT_BUILD_ZIP_HASH, sem=True)
        self.assertEqual(code, 1)
        self.assertEqual([a["path"] for a in self._json("atoms.jsonl")],
                         ["script/c5.lua"])
        bad_gaps = [g for g in self._json("gaps.jsonl")
                    if g["path"] == "script/c6.lua"]
        self.assertTrue(bad_gaps
                        and all(g["gap_kind"] == "error" for g in bad_gaps))
        self.assertTrue(all(g["path"] == "script/c5.lua"
                            for g in self._json("guards.jsonl")))
        sm = self._json("coverage.json")["semantics_summary"]
        self.assertEqual((sm["semantic_error_cards"], sm["s1"]["rows"]),
                         (1, 1))

    def test_invoke_pool_survives_later_cards(self):
        """多卡池级 invoke 计数：后续无贡献卡不得清洗先卡贡献。"""
        from .summon_fixtures import summon
        inv = {"node": "Invoke", "obj": {"node": "Name", "id": "tc"},
               "method": "custom", "args": []}
        a = _op(7, _step(inv), _step(summon()))
        b = _op(8, _step(_duel("Destroy", TP)))
        self.assertEqual(self._run([a, b], sem=True), (0, None))
        recv = self._json("coverage.json")["special_summon_protocol"][
            "invoke_receiver"]
        self.assertGreater(sum(recv.values()), 0, recv)

    def test_summary_accounts_unattributed(self):
        """无 handler 卡按实际状态入账（摘要不得把不完整当唯一真实）。"""
        a = _op(9, _step(_duel("Destroy", TP)))
        b = _card(10, functions={"c10.op": _fn(_step(_duel("Destroy", TP)),
                                               params=("tp",))})
        self.assertEqual(self._run([a, b], sem=True), (0, None))
        sm = self._json("coverage.json")["semantics_summary"]
        self.assertEqual(sm["s1"]["by_status"],
                         {"attributed": 1, "unattributed": 1})
        self.assertEqual(sm["semantic_error_cards"], 0)

    def test_missing_argument_search_ledger_closed(self):
        """缺参 SendtoHand：合法保守行，SEARCH 计 unresolved 分账闭合。"""
        sh_empty = _duel("SendtoHand")
        sh_ok = _duel("SendtoHand", TP,
                      {"node": "ConstRef", "name": "REASON_EFFECT"})
        card = _card(11, functions={"c11.op": _fn(_step(sh_empty),
                                                  _step(sh_ok),
                                                  params=("tp",))},
                     effects=[{"handlers":
                               {"operation": "fn/c11.op"}}])
        self.assertEqual(self._run([card], sem=True), (0, None))
        leg = self._json("coverage.json")["semantics_summary"]["s2"][
            "legacy_search"]
        self.assertEqual(leg["rows"], 2)
        self.assertEqual(leg["rows"], leg["confirmed"] + leg["unresolved"])
        self.assertGreaterEqual(leg["unresolved"], 1)

    def test_pre_enrich_error_not_semantic(self):
        """source_sha_mismatch 在 enrich 前失败：不计 semantic_error_cards。"""
        good = _op(12, _step(_duel("Destroy", TP)))
        bad = _op(13, _step(_duel("Destroy", TP)))
        rows = [(s["source"]["path"], "card", "complete",
                 "a" * 64 if s is good else "b" * 64, json.dumps(s))
                for s in (good, bad)]
        _make_db(self.db, rows)
        from ..export import DEFAULT_BUILD_ZIP_HASH, run_export
        code, _ = run_export(self.db, self.out,
                             expect_zip=DEFAULT_BUILD_ZIP_HASH, sem=True)
        self.assertEqual(code, 1)
        sm = self._json("coverage.json")["semantics_summary"]
        self.assertEqual(sm["semantic_error_cards"], 0)
        self.assertEqual([a["path"] for a in self._json("atoms.jsonl")],
                         ["script/c12.lua"])

    def test_second_record_injection_quarantine(self):
        """坏卡卡内第二条记录注入：首条成功、次条失败；协议/Invoke 零残留。"""
        from .summon_fixtures import summon
        from ..export import DEFAULT_BUILD_ZIP_HASH, run_export
        invoke = {"node": "Invoke", "obj": {"node": "Name", "id": "tc"},
                  "method": "custom", "args": []}
        proto = [invoke, _step(summon()), _step(_duel("SpecialSummonComplete"))]
        good = _op(18, _step(_duel("Destroy", TP)), *proto)
        bad = _op(19, _step(_duel("Destroy", TP)), *proto)
        self.assertEqual(self._run([good], sem=True), (0, None))
        base_recv = self._json("coverage.json")["special_summon_protocol"][
            "invoke_receiver"]
        base_atoms = len(self._json("atoms.jsonl"))
        self.assertGreater(sum(base_recv.values()), 0)
        _make_db(self.db, [(s["source"]["path"], "card", "complete",
                            "a" * 64, json.dumps(s)) for s in (good, bad)])
        from .. import export_sem
        from ..export import DEFAULT_BUILD_ZIP_HASH, run_export
        real, seen = export_sem._row, []

        def flaky(script, record, engines, legacy):
            if record["path"] == "script/c19.lua":
                seen.append(record["site"])
                if len(seen) == 2:  # 卡内序第二条才失败（首条已成功处理）
                    raise RuntimeError("injected_second_record_failure")
            return real(script, record, engines, legacy)

        with patch.object(export_sem, "_row", flaky):
            code, _ = run_export(self.db, self.out,
                                 expect_zip=DEFAULT_BUILD_ZIP_HASH, sem=True)
        self.assertEqual(code, 1)
        self.assertEqual(len(seen), 2)
        atoms = self._json("atoms.jsonl")  # atoms/guards/协议组/Invoke 零残留
        self.assertTrue(atoms and all(a["path"] == "script/c18.lua"
                                      for a in atoms))
        self.assertEqual(len(atoms), base_atoms)
        self.assertTrue(all(g["path"] == "script/c18.lua"
                            for g in self._json("guards.jsonl")))
        ssp = self._json("coverage.json")["special_summon_protocol"]
        self.assertEqual(ssp["invoke_receiver"], base_recv)
        self.assertTrue(all(g["path"] != "script/c19.lua"
                            for g in ssp["groups"]))
        sm = self._json("coverage.json")["semantics_summary"]
        self.assertEqual((sm["semantic_error_cards"], sm["s1"]["rows"]),
                         (1, base_atoms))

if __name__ == "__main__":
    unittest.main()
