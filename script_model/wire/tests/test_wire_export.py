# -*- coding: utf-8 -*-
"""wire.export 测试 — 全池导出账目、原子 schema、缺口分类与确定性。

夹具库见 export_fixtures；闸门/退出码/证据核对纪律在 test_wire_export_gates。
红线：错误隔离不中断；三件语义产物逐字节确定；top_body 与匿名回调如实分类。
"""
import json
import os
import tempfile
import unittest

from .export_fixtures import _card, _duel, _make_db, _step


class WireExportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.tmp.name, "v2.sqlite3")
        self.out = os.path.join(self.tmp.name, "out")

    def tearDown(self):
        self.tmp.cleanup()

    def _rows(self, *scripts):
        out = []
        for s in scripts:
            blob = s if isinstance(s, str) else json.dumps(s)
            if isinstance(s, str):
                out.append((f"script/broken{len(out)}.lua", "card",
                            "complete", "a" * 64, blob))
                continue
            kind = "lib" if s.get("kind") == "lib" else "card"
            out.append((s["source"]["path"], kind,
                        s.get("status", "complete"), "a" * 64, blob))
        return out

    def _run(self, scripts, **kw):
        _make_db(self.db, self._rows(*scripts))
        from ..export import DEFAULT_BUILD_ZIP_HASH, run_export
        kw.setdefault("expect_zip", DEFAULT_BUILD_ZIP_HASH)
        return run_export(self.db, self.out, **kw)

    def _load(self, name):
        return [json.loads(line) for line in
                open(os.path.join(self.out, name), encoding="utf-8")]

    def test_accounting_and_atom_schema(self):
        effects = [{"handlers": {"operation": "fn/c1.op"}}]
        fn = {"c1.op": {"body": {"node": "Block",
                                 "body": [_step(_duel("Recover"))]}}}
        code, _ = self._run([_card(1, fn, effects=effects),
                             _card(2, {"c2.f": {"body": {"node": "Block",
                                         "body": [_step(_duel("Shuffle"))]}}})])
        self.assertEqual(code, 0)
        atoms, gaps = self._load("atoms.jsonl"), self._load("gaps.jsonl")
        per_card = json.load(open(os.path.join(self.out, "coverage.json"),
                                  encoding="utf-8"))["per_card"]
        self.assertEqual(len(per_card), 2)
        self.assertEqual(sum(r["n_atoms"] for r in per_card), len(atoms))
        self.assertEqual(sum(r["n_gaps"] for r in per_card), len(gaps))
        atom = atoms[0]
        for key in ("site", "effects", "effect_context_status", "source_kind",
                    "script_sha256", "function", "span", "atom_type",
                    "sub_type"):
            self.assertIn(key, atom)
        self.assertEqual(atom["effect_context_status"], "direct_reference")
        self.assertEqual(gaps[0]["gap_kind"], "unsupported_call")
        self.assertEqual(gaps[0]["detail"]["method"], "Shuffle")
        by_path = {r["path"]: r["status"] for r in per_card}
        self.assertEqual(by_path["script/c1.lua"], "ok_records")
        self.assertEqual(by_path["script/c2.lua"], "gaps_detected")

    def test_top_body_wired_is_uncovered(self):
        top = {"node": "Block", "body": [_step(_duel("Destroy"), span=9)]}
        self._run([_card(3, top_body=top)])
        gaps = self._load("gaps.jsonl")
        self.assertEqual(gaps[0]["gap_kind"], "uncovered_wired_site")
        self.assertEqual(gaps[0]["detail"], {"method": "Destroy",
                                             "form": "Call"})
        self.assertTrue(gaps[0]["site"].startswith("/top_body/"))

    def test_site_pointer_resolves_to_call_node(self):
        fn = {"c30.op": {"body": {"node": "Block",
                                  "body": [_step(_duel("Destroy"))]}}}
        script = _card(30, fn)
        self._run([script])
        atom = self._load("atoms.jsonl")[0]
        self.assertTrue(atom["site"].startswith("/functions/c30.op/body/"))
        node = script
        for token in atom["site"].split("/")[1:]:
            token = token.replace("~1", "/").replace("~0", "~")
            node = node[int(token)] if isinstance(node, list) else node[token]
        self.assertEqual(node["node"], "Call")
        self.assertEqual(node["callee"]["name"], "Destroy")

    def test_null_script_and_null_functions_isolated(self):
        good = _card(31, {"c31.f": {"body": {"node": "Block",
                                             "body": [_step(_duel("Recover"))],
                                             }}})
        broken_fns = _card(32)
        broken_fns["functions"] = {"c32.op": None}
        code, _ = self._run([good, "null", broken_fns])
        self.assertEqual(code, 1)
        per_card = json.load(open(os.path.join(self.out, "coverage.json"),
                                  encoding="utf-8"))["per_card"]
        statuses = [r["status"] for r in per_card]
        self.assertEqual(statuses.count("error"), 2)
        self.assertEqual(statuses.count("ok_records"), 1)
        atoms = self._load("atoms.jsonl")
        self.assertEqual([a["card_id"] for a in atoms], [31])
        self.assertIn("sub_type", atoms[0])

    def test_sql_null_json_isolated(self):
        good = _card(33, {"c33.f": {"body": {"node": "Block",
                                             "body": [_step(_duel("Recover"))],
                                             }}})
        _make_db(self.db, [("script/c33.lua", "card", "complete", "a" * 64,
                            json.dumps(good)),
                           ("script/cnull.lua", "card", "complete",
                            "a" * 64, None)])
        from ..export import DEFAULT_BUILD_ZIP_HASH, run_export
        code, _ = run_export(self.db, self.out,
                             expect_zip=DEFAULT_BUILD_ZIP_HASH)
        self.assertEqual(code, 1)
        per_card = json.load(open(os.path.join(self.out, "coverage.json"),
                                  encoding="utf-8"))["per_card"]
        statuses = {r["path"]: r["status"] for r in per_card}
        self.assertEqual(statuses["script/cnull.lua"], "error")
        self.assertEqual(statuses["script/c33.lua"], "ok_records")
        error_rows = [g for g in self._load("gaps.jsonl")
                      if g["gap_kind"] == "error"]
        self.assertEqual(len(error_rows), 1)
        self.assertIn("NoneType", error_rows[0]["detail"]["exception"])

    def test_empty_database_refused_full_mode(self):
        _make_db(self.db, [])
        from ..export import DEFAULT_BUILD_ZIP_HASH, run_export
        self.assertEqual(run_export(self.db, self.out,
                                    expect_zip=DEFAULT_BUILD_ZIP_HASH),
                         (2, "empty_selection"))
        self.assertFalse(os.path.exists(os.path.join(self.out,
                                                     "coverage.json")))

    def test_anonymous_function_no_direct_reference(self):
        fn = {"c4.anon": {"body": {"node": "Block",
                                   "body": [_step(_duel("Recover"))]}}}
        effects = [{"handlers": {"operation": "fn/c4.other"}}]
        self._run([_card(4, fn, effects=effects)])
        atom = self._load("atoms.jsonl")[0]
        self.assertEqual(atom["effects"], [])
        self.assertEqual(atom["effect_context_status"], "no_direct_reference")

    def test_v2_partial_outranks_gaps(self):
        fn = {"c5.f": {"body": {"node": "Block",
                                "body": [_step(_duel("Draw"))]}}}
        self._run([_card(5, fn, status="partial", unexplained=["u1"])])
        per_card = json.load(open(os.path.join(self.out, "coverage.json"),
                                  encoding="utf-8"))["per_card"]
        self.assertEqual(per_card[0]["status"], "v2_partial")
        kinds = {g["gap_kind"] for g in self._load("gaps.jsonl")}
        self.assertIn("unexplained_construct", kinds)

    def test_bad_json_isolated_error_exit1(self):
        good = _card(6, {"c6.f": {"body": {"node": "Block",
                                           "body": [_step(_duel("Recover"))]}}})
        code, _ = self._run([good, "{not json"])
        self.assertEqual(code, 1)
        per_card = json.load(open(os.path.join(self.out, "coverage.json"),
                                  encoding="utf-8"))["per_card"]
        self.assertEqual([r["status"] for r in per_card], ["error",
                                                           "ok_records"])
        self.assertIn("error", {g["gap_kind"] for g in
                                self._load("gaps.jsonl")})

    def test_determinism(self):
        fn = {"c10.f": {"body": {"node": "Block",
                                 "body": [_step(_duel("Destroy"))]}}}
        effects = [{"handlers": {"operation": "fn/c10.f"}}]
        self._run([_card(10, fn, effects=effects)])
        first = {n: open(os.path.join(self.out, n), "rb").read()
                 for n in ("atoms.jsonl", "gaps.jsonl", "coverage.json")}
        second = os.path.join(self.tmp.name, "out2")
        from ..export import DEFAULT_BUILD_ZIP_HASH, run_export
        run_export(self.db, second, expect_zip=DEFAULT_BUILD_ZIP_HASH)
        for name, blob in first.items():
            self.assertEqual(blob,
                             open(os.path.join(second, name), "rb").read(),
                             name)
        self.assertTrue(os.path.exists(os.path.join(second, "run.json")))


if __name__ == "__main__":
    unittest.main()
