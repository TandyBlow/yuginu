"""Gate failures produce no artifacts; failed cards do not leak into totals."""
import contextlib
import hashlib
import io
import json
import pathlib
import sqlite3
import unittest
from unittest.mock import patch
from . import test_completeness as fixtures
from ..completeness_run import run_completeness
from ..completeness_rows import card_rows
from ..completeness_reconcile import declarations


class InputAndFailureTests(unittest.TestCase):
    def setUp(self):
        self.base = fixtures.RunTests()
        self.base.setUp()
        self.addCleanup(self.base.doCleanups)
        self.out = pathlib.Path(self.base.tmp.name) / "refused"

    def _run(self, **kwargs):
        with contextlib.redirect_stdout(io.StringIO()):
            return run_completeness(self.base.db, self.out, **kwargs)

    def test_wrong_archive_does_not_create_output(self):
        wrong = pathlib.Path(self.base.tmp.name) / "wrong.zip"
        wrong.write_bytes(b"wrong source archive")
        code, reason = self._run(lua_zip=wrong)
        self.assertEqual(code, 2)
        self.assertIn("lua_zip_version_mismatch", reason)
        self.assertFalse(self.out.exists())

    def test_source_header_does_not_match_database(self):
        with sqlite3.connect(self.base.db) as conn:
            value = json.loads(conn.execute("SELECT json FROM v2_script WHERE kind='card'").fetchone()[0])
            value["source"]["sha256"] = "f" * 64
            conn.execute("UPDATE v2_script SET json=? WHERE kind='card'", (json.dumps(value),))
        code, reason = self._run()
        self.assertEqual(code, 2)
        self.assertIn("document_source_mismatch", reason)
        self.assertFalse(self.out.exists())

    def test_missing_tables_are_gate_refusal(self):
        with sqlite3.connect(self.base.db) as conn:
            conn.execute("DROP TABLE meta")
        code, reason = self._run()
        self.assertEqual(code, 2)
        self.assertIn("input_contract", reason)
        self.assertFalse(self.out.exists())

    def test_failed_library_does_not_contaminate_counts(self):
        def fail_library(path, *args):
            if path.endswith("utility.lua"):
                raise RuntimeError("injected")
            return card_rows(path, *args)
        with patch("script_model.wire.completeness_run.card_rows", side_effect=fail_library):
            code, _ = self._run()
        self.assertEqual(code, 1)
        run = json.loads((self.out / "run.json").read_text(encoding="utf-8"))
        self.assertEqual(run["accounting_complete_cards"], 1)
        self.assertEqual(run["counts"], {"cards": 2, "closed": 0, "gap_listed": 1, "audit_failed": 1})
        entries = [json.loads(l) for l in (self.out / "node_ledger.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertTrue(all(r["path"] == "script/c1.lua" for r in entries))
        failed = json.loads((self.out / "per_card.jsonl").read_text(encoding="utf-8").splitlines()[-1])
        self.assertEqual(failed["gaps"][0]["gap_id"], "G-audit-" + hashlib.sha256(b"script/utility.lua").hexdigest()[:16])

    def test_same_span_occurrences_and_surplus_attrs(self):
        source = [("script/a.lua", 10, f"/functions/f/body/body/{i}/expr", "SetCode") for i in range(3)]
        attrs = [("script/a.lua", 10, "/effects/0/attrs/0/args", "SetCode")]
        row = declarations(source, attrs)[0]
        self.assertEqual(row["matched"], 1)
        self.assertEqual(row["unmatched_source_positions"],
                         ["script/a.lua#/functions/f/body/body/1/expr", "script/a.lua#/functions/f/body/body/2/expr"])
        row = declarations(source[:1], attrs + [("script/a.lua", 10, "/effects/0/attrs/1/args", "SetCode")])[0]
        self.assertEqual((row["matched"], row["unmatched_source"], row["unmatched_attrs"]), (1, 0, 1))


if __name__ == "__main__":
    unittest.main()
