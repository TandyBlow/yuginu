# -*- coding: utf-8 -*-
"""S2 verifier 自身负例（V01-V07 面）：独立重放比对抓伪造——无关见证/
无源引擎值/擦除区域/改函数/参数与入口伪造/伪造派生；真实行与诚实
unknown 放行。"""
import copy
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from .semantics_fixtures import card, effect, fndef, name, step
from .test_receiver_provenance import assign, call
from .test_semantics_targets import DECK, rows_of, sel

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "docs" / "wire"))
from verify_semantics_targets import check_legacy, check_row  # noqa: E402


def checked(script, row):
    try:
        check_row(script, row, {}, {"function": row["function"]})
        return True
    except AssertionError:
        return False


class VerifyRowTests(unittest.TestCase):
    def setUp(self):
        self.normal = card({"s.op": fndef(
            assign(["g"], [sel(DECK)]),
            step(call("Duel", "Destroy", name("g"))), params=("e", "tp"))},
            effects=[effect({"operation": "fn/s.op"})])
        self.unknown_doc = card({"s.op": fndef(
            step(call("Duel", "Destroy", name("cfg"))), params=("e", "tp"))},
            effects=[effect({"operation": "fn/s.op"})])
        recs = {r["atom_type"]: r["_row"] for r in rows_of(self.normal)}
        self.genuine = recs["DESTROY"]
        unk = [r["_row"] for r in rows_of(self.unknown_doc)
               if r["atom_type"] == "DESTROY"]
        self.genuine_unknown = unk[0]

    def test_controls_genuine_rows_accepted(self):
        self.assertTrue(checked(self.normal, self.genuine))
        self.assertTrue(checked(self.unknown_doc, self.genuine_unknown))

    def test_v01_unrelated_selector_rejected(self):
        forged = copy.deepcopy(self.genuine_unknown)
        forged.update(origin="select", unknown_reason=None,
                      source_locations=["DECK"],
                      witnesses=["/functions/s.op/body/body/0/values/0"])
        self.assertFalse(checked(self.unknown_doc, forged))

    def test_v02_engine_without_source_rejected(self):
        forged = copy.deepcopy(self.genuine_unknown)
        forged.update(origin="engine_value", unknown_reason=None,
                      engine_api="GetFirstTarget", witnesses=[])
        self.assertFalse(checked(self.unknown_doc, forged))

    def test_v03_erased_known_locations_rejected(self):
        forged = copy.deepcopy(self.genuine)
        forged["source_locations"] = []
        self.assertFalse(checked(self.normal, forged))

    def test_v04_function_identity_rejected(self):
        forged = copy.deepcopy(self.genuine)
        forged["function"] = "FORGED_FUNCTION"
        self.assertFalse(checked(self.normal, forged))

    def test_v05_parameter_and_entry_forgery_rejected(self):
        doc = card({"s.destroy": fndef(
            step(call("Duel", "Destroy", name("tc"))), params=("e", "tc"))},
            effects=[effect({"operation": "fn/s.destroy"})])
        genuine = [r["_row"] for r in rows_of(doc)
                   if r["atom_type"] == "DESTROY"][0]
        forged = copy.deepcopy(genuine)
        forged["param_index"] = -1
        forged["entry"] = [[999999, "operation", "direct", None]]
        self.assertFalse(checked(doc, forged))

    def test_v06_forged_derivation_rejected(self):
        forged = copy.deepcopy(self.genuine)
        forged["derivations"] = [{"op": "FORGED_OPERATION",
                                  "ptrs": [forged["target_ptr"]]}]
        self.assertFalse(checked(self.normal, forged))

    def test_v06b_real_node_as_operation_evidence_rejected(self):
        # 合法节点≠合法来源：真选卡指针充当派生证据同样与重算不符
        forged = copy.deepcopy(self.genuine)
        forged["derivations"] = [{"op": "Filter",
                                  "ptrs": [forged["witnesses"][0]]}]
        self.assertFalse(checked(self.normal, forged))


class VerifyLegacyTests(unittest.TestCase):
    def test_legacy_mismatch_rejected(self):
        doc = self.normal = card({"s.op": fndef(
            assign(["g"], [sel(DECK)]),
            step(call("Duel", "SendtoHand", name("g"))), params=("e", "tp"))},
            effects=[effect({"operation": "fn/s.op"})])
        recs = {r["atom_type"]: r["_row"] for r in rows_of(doc)}
        frozen = {("script/c1.lua", recs["SEARCH"]["site"], "SEARCH"): {
            "linkage": "unresolved", "source_locations": [], "via": "g"}}
        with self.assertRaises(AssertionError):
            check_legacy([recs["SEARCH"]], frozen)

    def test_legacy_equal_passes(self):
        doc = card({"s.op": fndef(
            assign(["g"], [sel(DECK)]),
            step(call("Duel", "SendtoHand", name("g"))), params=("e", "tp"))},
            effects=[effect({"operation": "fn/s.op"})])
        recs = {r["atom_type"]: r["_row"] for r in rows_of(doc)}
        row = recs["SEARCH"]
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
