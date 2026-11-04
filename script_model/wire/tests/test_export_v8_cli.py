# -*- coding: utf-8 -*-
"""v8 CLI 真运行：hash/evidence/选集透传、禁读冻结目录自包含、行限闸。"""
import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from .test_cli_wire import ROOT, _cli
from .v8_fixtures import ATM, COV, GDS, RUN, Env

FIVE = {"atoms.jsonl", "gaps.jsonl", "guards.jsonl", "coverage.json",
        "run.json"}


class ExportV8CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.env = Env(self.tmp.name)

    def test_real_cli_hash_evidence_and_refusal(self):
        out = Path(self.tmp.name) / "cli"
        conn = sqlite3.connect(self.env.db)
        conn.execute("UPDATE meta SET value='fixture-custom-hash' "
                     "WHERE key='build_zip_hash'")
        conn.commit()
        conn.close()
        evidence = "docs/tasks/atom-contract-v2/runs/20261023-destroy-08c" \
                   "/bindings.csv"
        proc = _cli("wire-export-v8", "--db", str(self.env.db),
                    "--out", str(out), "--expect-build-zip-hash",
                    "fixture-custom-hash", "--evidence-bindings", evidence)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("wire-export-v8 done (exit=0)", proc.stdout)
        self.assertEqual(set(p.name for p in out.iterdir()), FIVE)
        run = json.loads((out / RUN).read_text(encoding="utf-8"))
        self.assertEqual((run["schema"], run["parameters"],
                          run["expect_build_zip_hash"]),
                         ("v8", True, "fixture-custom-hash"))
        self.assertTrue((run["evidence"] or "").endswith("bindings.csv"))
        refused = Path(self.tmp.name) / "refused"
        proc = _cli("wire-export-v8", "--db", str(self.env.db),
                    "--out", str(refused), "--expect-build-zip-hash",
                    "FORGED")
        self.assertEqual(proc.returncode, 2, proc.stderr)
        self.assertIn("build_zip_hash_mismatch", proc.stdout)
        self.assertFalse(refused.exists())

    def test_cli_cards_passthrough(self):
        out = Path(self.tmp.name) / "sel"
        proc = _cli("wire-export-v8", "--db", str(self.env.db),
                    "--out", str(out), "--cards", "1")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        run = json.loads((out / RUN).read_text(encoding="utf-8"))
        self.assertEqual(run["cards"], [1])
        self.assertEqual(run["rows"], 1)

    def test_cli_self_contained_under_read_denial(self):
        out = Path(self.tmp.name) / "selfcontained"
        code = '''import os, runpy, sys
blocked = os.path.normcase(os.path.abspath("script_model/docs/wire")) + os.sep
def audit(event, args):
    if event == "open" and isinstance(args[0], (str, bytes, os.PathLike)):
        path = os.path.normcase(os.path.abspath(os.fsdecode(args[0])))
        if path.startswith(blocked):
            raise RuntimeError("frozen sidecar read denied: " + path)
sys.addaudithook(audit)
sys.argv = ["script_model.cli", "wire-export-v8", "--db", sys.argv[1], "--out", sys.argv[2]]
runpy.run_module("script_model.cli", run_name="__main__")
'''
        proc = subprocess.run([sys.executable, "-B", "-c", code,
                               str(self.env.db), str(out)],
                              cwd=ROOT, capture_output=True, text=True,
                              timeout=120)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        for name in (ATM, "gaps.jsonl", GDS, COV):
            self.assertEqual((out / name).read_bytes(),
                             (Path(self.tmp.name) / "art" / name)
                             .read_bytes(), name)

    def test_help_entries(self):
        for cmd in ("wire-export-v8", "wire-export-v7", "wire-export",
                    "wire-actions", "wire-reasons"):
            proc = _cli(cmd, "--help")
            self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("--evidence-bindings",
                      _cli("wire-export-v8", "--help").stdout)

    def test_compile_and_line_budgets(self):
        paths = [ROOT / "script_model" / name for name in
                 ("cli_wire.py", "cli_phases.py", "wire/export_v8.py",
                  "wire/export_params.py", "wire/export_params_summary.py")]
        paths += list((ROOT / "script_model/wire/tests").glob("*v8*.py"))
        paths += list((ROOT / "script_model/docs/wire")
                      .glob("verify_export_v8*.py"))
        self.assertGreaterEqual(len(paths), 12)
        for path in paths:
            source = path.read_text(encoding="utf-8")
            compile(source, str(path), "exec")
            self.assertLessEqual(len(source.splitlines()), 200, str(path))


if __name__ == "__main__":
    unittest.main()
