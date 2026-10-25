# -*- coding: utf-8 -*-
"""S1 行级身份与结论完整性（B1 收口）：direct 仅由 handlers 证成、
no_entry/入口集合须有输入依据、function 须与 site 词法身份一致。"""
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

from .semantics_fixtures import (card, destroy_step, effect, field, fndef,
                                 inv, name, rows_by_function, step)
from .test_receiver_provenance import call

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "docs" / "wire"))
from verify_semantics_v1 import check_against_v2  # noqa: E402


def _check(script, row):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        db = Path(td) / "x.sqlite3"
        conn = sqlite3.connect(db)
        conn.execute("create table v2_script(path text,json text)")
        conn.execute("insert into v2_script values (?,?)",
                     (script["source"]["path"], json.dumps(script)))
        conn.commit()
        conn.close()
        check_against_v2([row], db)


def _row(script, fn="s.destroy"):
    return rows_by_function(script)[fn][0]


class RowFactTests(unittest.TestCase):
    def test_registered_entry_cannot_pose_as_direct(self):
        script = card({"s.target": fndef(
            step(inv(name("e"), "SetOperation", field("s", "destroy"))),
            params=("e",)), "s.destroy": fndef(destroy_step())},
            effects=[effect({"target": "fn/s.target"})])
        row = _row(script)
        row["effect_attribution"]["entries"][0].update(
            mechanisms=["direct"], evidence=[])
        with self.assertRaises(AssertionError):
            _check(script, row)

    def test_known_direct_cannot_vanish_as_no_entry(self):
        script = card({"s.op": fndef(destroy_step())},
                      effects=[effect({"operation": "fn/s.op"})])
        row = _row(script, "s.op")
        row["effect_attribution"] = {"status": "unattributed", "entries": [],
                                     "resolution_complete": True}
        row["phase"] = {"value": None, "reason": "no_entry"}
        row["unknown_reasons"] = ["no_entry"]
        with self.assertRaises(AssertionError):
            _check(script, row)

    def test_function_cannot_be_swapped_with_kept_site(self):
        script = card({"s.op": fndef(destroy_step()), "s.other": fndef()},
                      effects=[effect({"operation": "fn/s.op"}),
                               effect({"operation": "fn/s.other"})])
        row = _row(script, "s.op")
        row["function"] = "s.other"
        row["effect_attribution"]["entries"][0]["effect_index"] = 1
        with self.assertRaises(AssertionError):
            _check(script, row)

    def test_genuine_direct_row_passes_row_facts(self):
        script = card({"s.op": fndef(destroy_step())},
                      effects=[effect({"operation": "fn/s.op"})])
        _check(script, _row(script, "s.op"))  # 正控制：真实行不得误伤

    def test_no_entry_on_incomplete_row_still_needs_basis(self):
        # 不完整行（resolution_complete=False）的 no_entry 同样须有输入依据
        script = card({"s.op": fndef(destroy_step())},
                      effects=[effect({"operation": "fn/s.op"})])
        row = _row(script, "s.op")
        row["effect_attribution"] = {"status": "unattributed", "entries": [],
                                     "resolution_complete": False}
        row["unknown_reasons"] = ["no_entry"]
        with self.assertRaises(AssertionError):
            _check(script, row)

    def test_partial_handler_deletion_on_complete_row_rejected(self):
        # 完整行删掉同函数另一 handler 入口：仅入口集合核验承重
        script = card({"s.op": fndef(destroy_step())},
                      effects=[effect({"operation": "fn/s.op"}),
                               effect({"cost": "fn/s.op"})])
        row = _row(script, "s.op")
        self.assertEqual(len(row["effect_attribution"]["entries"]), 2)
        row["effect_attribution"]["entries"] = \
            row["effect_attribution"]["entries"][:1]
        with self.assertRaises(AssertionError):
            _check(script, row)

    def _forged_call(self, script, ptr):
        row = _row(script)
        self.assertEqual(row["effect_attribution"]["status"], "unattributed")
        row["effect_attribution"] = {"status": "attributed", "entries": [{
            "effect_index": 0, "role": "operation",
            "mechanisms": ["call_chain"], "evidence": [ptr]}],
            "resolution_complete": True}
        row["phase"] = {"value": "operation", "reason": None}
        row["unknown_reasons"] = []
        with self.assertRaises(AssertionError):
            _check(script, row)

    def test_mirror_mixed_target_dead_freeze_rejects_forged_call(self):
        getid = {"node": "Call", "callee": {"node": "Name", "id": "GetID"},
                 "args": []}
        script = card({"s.op": fndef(
            {"node": "Assign",
             "targets": [name("s"), field("s", "destroy")],
             "values": [name("cfg"), name("other")]},
            {"node": "Assign", "targets": [name("s")], "values": [getid]},
            step(call("s", "destroy"))),
            "s.destroy": fndef(destroy_step())},
            effects=[effect({"operation": "fn/s.op"})])
        self._forged_call(script, "/functions/s.op/body/body/2/expr/callee")

    def test_mirror_shadowed_getid_rejects_forged_call(self):
        # s.worker 自身即 handler（origin 可证成）：仅镜像 GetID 绑定承重
        getid = {"node": "Call", "callee": {"node": "Name", "id": "GetID"},
                 "args": []}
        script = card({
            "s.worker": fndef({"node": "LocalAssign",
                               "targets": [name("s")], "values": [getid]},
                              step(call("s", "destroy")), params=("GetID",)),
            "s.destroy": fndef(destroy_step())},
            effects=[effect({"operation": "fn/s.worker"})])
        self._forged_call(script,
                          "/functions/s.worker/body/body/1/expr/callee")


if __name__ == "__main__":
    unittest.main()
