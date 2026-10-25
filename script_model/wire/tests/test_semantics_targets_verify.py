# -*- coding: utf-8 -*-
"""S2 verifier 自身负例：篡改行（origin/见证/legacy/入口/缺参）各自精确变红。"""
import sys
import unittest
from pathlib import Path

from .semantics_fixtures import card, effect, fndef, name, step
from .test_receiver_provenance import assign, call
from .test_semantics_targets import rows_of, sel

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "docs" / "wire"))
from verify_semantics_targets import check_legacy, check_row  # noqa: E402

DECK = {"node": "ConstRef", "name": "LOCATION_DECK"}


def script_and_rows():
    script = card({"s.op": fndef(
        assign(["g"], [sel(DECK)]),
        step(call("Duel", "Destroy", name("g"))),
        step(call("Duel", "SendtoHand", name("g"))), params=("e", "tp"))},
        effects=[effect({"operation": "fn/s.op"})])
    recs = {r["atom_type"]: r for r in rows_of(script)}
    return script, recs


class VerifyRowNegativeTests(unittest.TestCase):
    def setUp(self):
        self.script, self.recs = script_and_rows()
        self.destroy = self.recs["DESTROY"]["_row"]

    def test_genuine_rows_pass(self):
        for atom in ("DESTROY", "SEARCH", "SEND_TO_HAND"):
            check_row(self.script, self.recs[atom]["_row"], {})

    def test_foreign_witness_api_rejected(self):
        row = dict(self.destroy)
        row["witnesses"] = ["/functions/s.op/body/body/2/expr"]
        with self.assertRaises(AssertionError):
            check_row(self.script, row, {})

    def test_locations_beyond_witness_regions_rejected(self):
        row = dict(self.destroy, source_locations=["HAND"])
        with self.assertRaises(AssertionError):
            check_row(self.script, row, {})

    def test_broken_pointer_rejected(self):
        row = dict(self.destroy, target_ptr="/functions/s.op/body/body/9/x")
        with self.assertRaises(AssertionError):
            check_row(self.script, row, {})

    def test_wrong_slot_pointer_rejected(self):
        ptr = self.destroy["target_ptr"].replace("/args/0", "/args/1")
        row = dict(self.destroy, target_ptr=ptr)
        with self.assertRaises(AssertionError):
            check_row(self.script, row, {})

    def test_unknown_row_without_reason_rejected(self):
        row = dict(self.destroy, origin="unknown", unknown_reason=None)
        with self.assertRaises(AssertionError):
            check_row(self.script, row, {})

    def test_missing_argument_needs_short_args(self):
        row = dict(self.destroy, unknown_reason="missing_argument")
        with self.assertRaises(AssertionError):
            check_row(self.script, row, {})

    def test_not_applicable_row_shape(self):
        draw = dict(self.destroy, atom_type="DRAW", applicable=False,
                    origin=None, unknown_reason="not_applicable")
        check_row(self.script, draw, {})  # 形状合法即过


class VerifyLegacyTests(unittest.TestCase):
    def test_legacy_mismatch_rejected(self):
        _script, recs = script_and_rows()
        frozen = {("script/c1.lua", recs["SEARCH"]["site"], "SEARCH"): {
            "linkage": "unresolved", "source_locations": [], "via": "g"}}
        with self.assertRaises(AssertionError):
            check_legacy([recs["SEARCH"]["_row"]], frozen)

    def test_legacy_equal_passes(self):
        _script, recs = script_and_rows()
        row = recs["SEARCH"]["_row"]
        frozen = {("script/c1.lua", recs["SEARCH"]["site"], "SEARCH"):
                  dict(row["legacy_search"])}
        self.assertEqual(check_legacy([row], frozen), 1)


class RunTargetsE2ETests(unittest.TestCase):
    def test_run_targets_wiring(self):
        # 端到端：驱动（gate→records→engine→行装配→coverage）接线锁
        import contextlib
        import io
        import json as _json
        import sqlite3
        import tempfile
        from pathlib import Path as _Path
        from script_model.wire.gate import DEFAULT_BUILD_ZIP_HASH
        from script_model.wire.targets_run import run_targets
        script = card({"s.op": fndef(
            assign(["g"], [sel(DECK)]),
            step(call("Duel", "Destroy", name("g"))), params=("e", "tp"))},
            effects=[effect({"operation": "fn/s.op"})])
        with tempfile.TemporaryDirectory() as td:
            db, out = _Path(td) / "in.sqlite3", _Path(td) / "out"
            conn = sqlite3.connect(db)
            conn.execute("create table meta(key text,value text)")
            conn.executemany("insert into meta values (?,?)", [
                ("build_complete", "1"),
                ("build_zip_hash", DEFAULT_BUILD_ZIP_HASH)])
            conn.execute("create table v2_script(path,kind,status,"
                         "sha256,json)")
            conn.execute("insert into v2_script values (?,?,?,?,?)",
                         (script["source"]["path"], "card", "complete",
                          script["source"]["sha256"], _json.dumps(script)))
            conn.commit()
            conn.close()
            with contextlib.redirect_stdout(io.StringIO()):
                code, reason = run_targets(db, out)
            self.assertEqual((code, reason), (0, None))
            rows = [_json.loads(l) for l in
                    (out / "semantics-targets.jsonl").read_text(
                        encoding="utf-8").splitlines()]
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["origin"], "select")


if __name__ == "__main__":
    unittest.main()
