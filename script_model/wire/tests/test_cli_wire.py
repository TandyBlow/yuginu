# -*- coding: utf-8 -*-
"""CLI 回归闸：全部改动文件（含测试与核验器）编译检查；真实子命令执行。

覆盖 P1 的退出条件：cli_phases/cli_wire/cli 的语法与装配、wire-actions 的
真实小夹具执行与参数透传、既有 wire-export / wire-export-v7 入口可启动且
可运行。测试不 patch，全部走 `python -m script_model.cli` 子进程。
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from .export_fixtures import _make_db, _step
from .test_export_sem import _op
from .test_semantics_actions import const, duel, name

ROOT = Path(__file__).resolve().parents[3]
CHANGED = (
    "script_model/cli.py",
    "script_model/cli_wire.py",
    "script_model/cli_phases.py",
    "script_model/wire/actions.py",
    "script_model/wire/actions_run.py",
    "script_model/wire/tests/test_cli_wire.py",
    "script_model/wire/tests/test_semantics_actions.py",
    "script_model/wire/tests/test_semantics_actions_run.py",
    "script_model/wire/tests/test_semantics_actions_negatives.py",
    "script_model/wire/tests/test_semantics_actions_identity.py",
    "script_model/wire/tests/test_semantics_actions_verifier.py",
    "script_model/wire/tests/test_semantics_actions_verify_v7.py",
    "script_model/wire/tests/actions_fixtures.py",
    "script_model/docs/wire/verify_semantics_actions.py",
    "script_model/docs/wire/verify_actions_mirror.py",
    "script_model/docs/wire/verify_actions_contract.py",
    "script_model/wire/closure_run.py",
    "script_model/wire/closure_runmeta.py",
    "script_model/wire/closure_fold.py",
    "script_model/wire/closure_identity.py",
    "script_model/docs/wire/verify_closure_rows.py",
    "script_model/docs/wire/verify_closure_replay.py",
    "script_model/docs/wire/verify_closure_fidelity.py",
    "script_model/docs/wire/verify_closure_independent.py",
    "script_model/docs/wire/verify_closure_determinism.py",
    "script_model/docs/wire/verify_closure_payloads.py",
    "script_model/docs/wire/verify_closure_payload_handlers.py",
    "script_model/docs/wire/verify_closure_common.py",
    "script_model/wire/tests/test_closure_records.py",
    "script_model/wire/tests/test_closure_mutations.py",
)


def _cli(*argv):
    return subprocess.run([sys.executable, "-B", "-m", "script_model.cli",
                           *argv], cwd=str(ROOT), capture_output=True,
                          text=True, encoding="utf-8", errors="replace",
                          timeout=600)


def _card(cid):
    return _op(cid, _step(duel("Remove", name("g"), const("POS_FACEUP"),
                               const("REASON_EFFECT"))),
               _step(duel("Destroy", name("g"))))


class CompileGateTests(unittest.TestCase):
    def test_changed_files_compile(self):
        for rel in CHANGED:
            path = ROOT / rel
            self.assertTrue(path.is_file(), rel)
            source = path.read_text(encoding="utf-8")
            compile(source, str(path), "exec")  # 语法闸

    def test_cli_module_imports_clean(self):
        from script_model import cli, cli_phases, cli_wire
        self.assertTrue(callable(cli_wire.register_wire_parsers))
        self.assertTrue(callable(cli_phases.cmd_wire_actions))
        self.assertTrue(callable(cli.main))


class WireActionsCliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.tmp.name, "v2.sqlite3")
        self.out = os.path.join(self.tmp.name, "actions")
        scripts = [_card(1), _card(2)]
        _make_db(self.db, [(s["source"]["path"], "card", "complete",
                            "a" * 64, json.dumps(s)) for s in scripts])

    def tearDown(self):
        self.tmp.cleanup()

    def test_real_run_and_passthrough(self):
        proc = _cli("wire-actions", "--db", self.db, "--out", self.out)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("wire-actions done (exit=0)", proc.stdout)
        rows = [json.loads(line) for line in
                open(os.path.join(self.out, "semantics-actions.jsonl"),
                     encoding="utf-8").read().splitlines()]
        self.assertEqual(len(rows), 4)
        self.assertEqual({r["path"] for r in rows},
                         {"script/c1.lua", "script/c2.lua"})
        cov = json.load(open(os.path.join(
            self.out, "semantics-actions-coverage.json"), encoding="utf-8"))
        self.assertEqual((cov["rows"], cov["input_rows"]), (4, 2))
        self.assertEqual(cov["errors"], [])

    def test_expect_hash_passthrough_refusal(self):
        target = os.path.join(self.tmp.name, "refused")
        proc = _cli("wire-actions", "--db", self.db, "--out", target,
                    "--expect-build-zip-hash", "FORGED")
        self.assertEqual(proc.returncode, 2, proc.stderr)
        self.assertIn("build_zip_hash_mismatch", proc.stdout)
        self.assertFalse(os.path.exists(target))  # 闸门拒绝零产物

    def test_help_entries_start(self):
        for cmd in ("wire-actions", "wire-export", "wire-export-v7",
                    "wire-closure"):
            proc = _cli(cmd, "--help")
            self.assertEqual(proc.returncode, 0, f"{cmd}: {proc.stderr}")
            self.assertIn("--expect-build-zip-hash", proc.stdout)


class WireClosureCliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = os.path.join(self.tmp.name, "closure")

    def tearDown(self):
        self.tmp.cleanup()

    def test_closure_pilot_runs(self):
        proc = _cli("wire-closure", "--out", self.out)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(set(os.listdir(self.out)),
                         {"closure_records.jsonl", "closure_cards.jsonl",
                          "closure_run.json"})
        run = json.load(open(os.path.join(self.out, "closure_run.json"),
                             encoding="utf-8"))
        self.assertEqual(run["schema"], "closure-run-v1")
        self.assertEqual(run["counts"]["root_cards"], 8)
        self.assertEqual(run["counts"]["unclaimed"], 0)
        self.assertEqual(run["counts"]["cards_closed"], 8)
        self.assertEqual(run["exit_code"], 0)

    def test_expect_hash_refusal(self):
        out = os.path.join(self.tmp.name, "refused")
        proc = _cli("wire-closure", "--out", out,
                    "--expect-build-zip-hash", "FORGED")
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        self.assertIn("build_zip_hash_mismatch", proc.stdout)
        self.assertFalse(os.path.exists(out))


class ExistingExportCliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.tmp.name, "v2.sqlite3")
        script = _card(3)
        _make_db(self.db, [(script["source"]["path"], "card", "complete",
                            "a" * 64, json.dumps(script))])

    def tearDown(self):
        self.tmp.cleanup()

    def test_wire_export_still_runs(self):
        out = os.path.join(self.tmp.name, "export")
        proc = _cli("wire-export", "--db", self.db, "--out", out)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(set(os.listdir(out)),
                         {"atoms.jsonl", "gaps.jsonl", "coverage.json",
                          "run.json"})

    def test_wire_export_v7_still_runs(self):
        out = os.path.join(self.tmp.name, "export_v7")
        proc = _cli("wire-export-v7", "--db", self.db, "--out", out)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(set(os.listdir(out)),
                         {"atoms.jsonl", "gaps.jsonl", "coverage.json",
                          "guards.jsonl", "run.json"})


if __name__ == "__main__":
    unittest.main()
