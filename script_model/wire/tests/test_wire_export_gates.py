# -*- coding: utf-8 -*-
"""wire.export 闸门/退出码测试 — 拒绝交付纪律与证据交叉核对红线。

红线：空选集/缺卡/闸门失败/版本失败策略必须非零且零产物；
交叉命中通过也不升级 DESTROY 类级状态（本批恒为部分支持）。
"""
import json
import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from .export_fixtures import _DB, _EVIDENCE, _card, _duel, _make_db, _step


class WireExportGateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.tmp.name, "v2.sqlite3")
        self.out = os.path.join(self.tmp.name, "out")

    def tearDown(self):
        self.tmp.cleanup()

    def _run(self, scripts, **kw):
        _make_db(self.db, self._rows(*scripts))
        from ..export import DEFAULT_BUILD_ZIP_HASH, run_export
        kw.setdefault("expect_zip", DEFAULT_BUILD_ZIP_HASH)
        return run_export(self.db, self.out, **kw)

    @staticmethod
    def _rows(*scripts):
        return [(s["source"]["path"], "card", s.get("status", "complete"),
                 "a" * 64, json.dumps(s)) for s in scripts]

    def _delivered(self):
        return os.path.exists(os.path.join(self.out, "atoms.jsonl"))

    def test_empty_or_missing_selection_refused(self):
        self.assertEqual(self._run([], cards=[]), (2, "empty_selection"))
        self.assertFalse(self._delivered())
        code, reason = self._run([_card(7)], cards=[999999])
        self.assertEqual(code, 2)
        self.assertIn("cards_not_found", reason)

    def test_gates_refuse(self):
        code, reason = self._run([_card(8)], expect_zip="f" * 64)
        self.assertEqual((code, reason), (2, "build_zip_hash_mismatch"))
        self.assertFalse(self._delivered())
        _make_db(self.db, self._rows(_card(8)))
        conn = sqlite3.connect(self.db)
        try:
            conn.execute("UPDATE meta SET value='0' "
                         "WHERE key='build_complete'")
            conn.commit()
        finally:
            conn.close()
        from ..export import DEFAULT_BUILD_ZIP_HASH, run_export
        self.assertEqual(run_export(self.db, self.out,
                                    expect_zip=DEFAULT_BUILD_ZIP_HASH),
                         (2, "build_incomplete"))
        self.assertFalse(self._delivered())

    def test_format_version_policy_refuses_delivery(self):
        code, reason = self._run([_card(9, fmt="3.0")])
        self.assertEqual((code, reason), (2, "format_version_policy"))
        self.assertFalse(os.path.exists(os.path.join(self.out,
                                                     "coverage.json")))

    def test_lost_site_alignment_is_error_not_silent_accounting(self):
        # map/scan 间身份对齐被破坏（模拟 json 往返）：记录全体失 site，
        # 必须按卡级 error + exit 1 交付，而非静默记 records_without_site
        from script_model.wire import export as export_module
        real_scan = export_module.scan_sources

        def round_tripped(script):
            return real_scan(json.loads(json.dumps(script)))

        script = _card(10, {"c10.op": {"body": {"node": "Block",
                                                "body": [_step(_duel("Draw"))]}}})
        with patch.object(export_module, "scan_sources", round_tripped):
            code, reason = self._run([script])
        self.assertEqual((code, reason), (1, None))
        coverage = json.load(open(os.path.join(self.out, "coverage.json"),
                                  encoding="utf-8"))
        self.assertEqual(coverage["record_accounting"]["records_without_site"], 1)
        self.assertEqual([r["status"] for r in coverage["per_card"]], ["error"])
        gaps = [json.loads(line) for line in open(
            os.path.join(self.out, "gaps.jsonl"), encoding="utf-8")]
        self.assertTrue(any(g["gap_kind"] == "error"
                            and "records_without_site:1" in g["detail"]["exception"]
                            for g in gaps))

    @unittest.skipUnless(os.path.exists(_DB) and os.path.exists(_EVIDENCE),
                         "真库/08c 账本不在本机")
    def test_evidence_dual_facts_and_no_upgrade(self):
        from ..export import DEFAULT_BUILD_ZIP_HASH, run_export
        code, _ = run_export(_DB, self.out, cards=[19688343],
                             expect_zip=DEFAULT_BUILD_ZIP_HASH,
                             evidence=_EVIDENCE)
        self.assertEqual(code, 0)
        coverage = json.load(open(os.path.join(self.out, "coverage.json"),
                                  encoding="utf-8"))
        check = coverage["reviewed_source_sites_check"]
        self.assertEqual((check["facts_total"], check["unique_sites"]),
                         (206, 205))
        self.assertEqual(check["facts_in_scope"], 2)
        self.assertEqual(check["unique_sites_in_scope"], 1)
        self.assertEqual(check["result"], "passed")
        self.assertEqual(coverage["families"]["DESTROY"]["status"],
                         "partial_support")
        self.assertEqual(coverage["meta"]["row_counts"]["card"], 1)
        self.assertEqual(coverage["rates"]["libs"]["total"], 0)

    @unittest.skipUnless(os.path.exists(_DB), "真库不在本机")
    def test_real_atom_site_pointer_roundtrip(self):
        from ..export import DEFAULT_BUILD_ZIP_HASH, run_export
        code, _ = run_export(_DB, self.out, cards=[10532969],
                             expect_zip=DEFAULT_BUILD_ZIP_HASH)
        self.assertEqual(code, 0)
        atom = json.loads(open(os.path.join(self.out, "atoms.jsonl"),
                               encoding="utf-8").read())
        script = json.loads(sqlite3.connect(_DB).execute(
            "SELECT json FROM v2_script WHERE path=?",
            (atom["path"],)).fetchone()[0])
        node = script
        for token in atom["site"].split("/")[1:]:
            token = token.replace("~1", "/").replace("~0", "~")
            node = node[int(token)] if isinstance(node, list) else node[token]
        self.assertEqual(node["node"], "Call")
        self.assertEqual(node["callee"]["name"], "Destroy")


if __name__ == "__main__":
    unittest.main()
