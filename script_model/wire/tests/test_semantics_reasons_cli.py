"""Real REASON CLI, DB-only proof, compile/line budgets and existing CLI checks."""
import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from .reasons_fixtures import COV, ROW, Env
from .test_cli_wire import ROOT, _cli


class ReasonCliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.env = Env(self.tmp.name)

    def test_real_cli_success_and_both_hash_passthrough_paths(self):
        out = Path(self.tmp.name) / "cli"
        conn = sqlite3.connect(self.env.db)
        conn.execute("UPDATE meta SET value='fixture-custom-hash' WHERE key='build_zip_hash'")
        conn.commit()
        conn.close()
        proc = _cli("wire-reasons", "--db", str(self.env.db), "--out", str(out),
                    "--expect-build-zip-hash", "fixture-custom-hash")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("wire-reasons done (exit=0)", proc.stdout)
        self.assertEqual(set(p.name for p in out.iterdir()), {ROW, COV})
        coverage = json.loads((out / COV).read_text(encoding="utf-8"))
        self.assertEqual(coverage["build_zip_hash"], "fixture-custom-hash")
        self.assertEqual((coverage["rows"], coverage["input_rows"]), (14, 2))
        refused = Path(self.tmp.name) / "refused"
        proc = _cli("wire-reasons", "--db", str(self.env.db), "--out", str(refused),
                    "--expect-build-zip-hash", "FORGED")
        self.assertEqual(proc.returncode, 2, proc.stderr)
        self.assertIn("build_zip_hash_mismatch", proc.stdout)
        self.assertFalse(refused.exists())

    def test_cli_under_read_denial_for_all_frozen_sidecars(self):
        out = Path(self.tmp.name) / "selfcontained"
        # Audit only filesystem reads. The CLI must derive candidates and facts from DB.
        code = '''import os, runpy, sys
blocked = os.path.normcase(os.path.abspath("script_model/docs/wire")) + os.sep
def audit(event, args):
    if event == "open" and isinstance(args[0], (str, bytes, os.PathLike)):
        path = os.path.normcase(os.path.abspath(os.fsdecode(args[0])))
        if path.startswith(blocked):
            raise RuntimeError("frozen sidecar read denied: " + path)
sys.addaudithook(audit)
sys.argv = ["script_model.cli", "wire-reasons", "--db", sys.argv[1], "--out", sys.argv[2]]
runpy.run_module("script_model.cli", run_name="__main__")
'''
        proc = subprocess.run([sys.executable, "-B", "-c", code, str(self.env.db), str(out)],
                              cwd=ROOT, capture_output=True, text=True, timeout=60)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        for name in (ROW, COV):
            self.assertEqual((out / name).read_bytes(), (self.env.art / name).read_bytes())

    def test_help_and_old_cli_entries(self):
        for cmd in ("wire-reasons", "wire-actions", "wire-export", "wire-export-v7"):
            proc = _cli(cmd, "--help")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("--expect-build-zip-hash", proc.stdout)

    def test_all_new_and_modified_python_compile_and_line_limits(self):
        paths = [ROOT / "script_model" / p for p in ("cli_wire.py", "cli_phases.py")]
        for folder, glob in (("wire", "reasons*.py"),
                             ("wire/tests", "*reasons*.py"),
                             ("docs/wire", "verify*reasons*.py")):
            paths.extend((ROOT / "script_model" / folder).glob(glob))
        self.assertGreaterEqual(len(paths), 14)
        for path in paths:
            source = path.read_text(encoding="utf-8")
            compile(source, str(path), "exec")
            self.assertLessEqual(len(source.splitlines()), 200, str(path))
