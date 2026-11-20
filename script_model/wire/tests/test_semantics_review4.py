# -*- coding: utf-8 -*-
"""S1 四轮复核回归：循环/DoStep 绑定、未声明槽位、证明边类型、跨文件语境。"""
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

from .semantics_fixtures import (card, destroy_step, effect, field, fndef,
                                 inv, name, rows_by_function, self_top, step)
from .test_receiver_provenance import call, reassign

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "docs" / "wire"))
from verify_semantics_proofs import validate_lib_context  # noqa: E402
from verify_semantics_v1 import check_against_v2  # noqa: E402


def _row(script, fn="s.destroy"):
    return rows_by_function(script)[fn][0]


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


class ControlFlowTests(unittest.TestCase):
    def test_repeat_condition_reads_post_body_state(self):
        repeat = {"node": "RepeatStep",
                  "body": {"node": "Block", "body": [reassign(["s"],
                                                              [name("cfg")])]},
                  "cond": call("s", "destroy")}
        script = card({"s.op": fndef(repeat),
                       "s.destroy": fndef(destroy_step())},
                      effects=[effect({"operation": "fn/s.op"})])
        self.assertEqual(_row(script)["effect_attribution"]["status"],
                         "unattributed")

    def test_do_block_write_shadows_after(self):
        do = {"node": "DoStep", "body": {"node": "Block", "body": [
            reassign(["s"], [name("cfg")])]}}
        script = card({"s.op": fndef(do, step(call("s", "destroy"))),
                       "s.destroy": fndef(destroy_step())},
                      effects=[effect({"operation": "fn/s.op"})])
        self.assertEqual(_row(script)["effect_attribution"]["status"],
                         "unattributed")

    def test_undeclared_slot_is_not_a_registration(self):
        script = card({"s.op": fndef(
            step(inv(name("e"), "GetHandler", field("s", "destroy"))),
            params=("e",)),
            "s.destroy": fndef(destroy_step())},
            effects=[effect({"operation": "fn/s.op"})])
        row = _row(script)
        self.assertEqual(row["effect_attribution"]["status"], "unattributed")
        self.assertIn("undeclared_slot", row["unknown_reasons"])
        self.assertEqual(row["registrations"][0]["why"], "undeclared_slot")


class ProofEdgeTypeTests(unittest.TestCase):
    def test_forged_top_level_origin_rejected(self):
        script = card({"s.op": fndef(), "s.destroy": fndef(destroy_step())},
                      effects=[effect({"operation": "fn/s.op"})],
                      top_body=self_top(step(call("s", "destroy"))))
        row = _row(script)
        row["effect_attribution"] = {"status": "attributed", "entries": [{
            "effect_index": 0, "role": "operation",
            "mechanisms": ["call_chain"],
            "evidence": ["/top_body/body/1/expr/callee"]}],
            "resolution_complete": True}
        row["phase"] = {"value": "operation", "reason": None}
        with self.assertRaises(AssertionError):
            _check(script, row)

    def test_value_arg_pointer_cannot_pose_as_call_edge(self):
        script = card({"s.op": fndef(
            step(inv(name("e"), "GetHandler", field("s", "destroy"))),
            params=("e",)),
            "s.destroy": fndef(destroy_step())},
            effects=[effect({"operation": "fn/s.op"})])
        row = _row(script)
        row["effect_attribution"] = {"status": "attributed", "entries": [{
            "effect_index": 0, "role": "operation",
            "mechanisms": ["call_chain"],
            "evidence": ["/functions/s.op/body/body/0/expr/args/0"]}],
            "resolution_complete": True}
        row["phase"] = {"value": "operation", "reason": None}
        with self.assertRaises(AssertionError):
            _check(script, row)


class LibContextTamperTests(unittest.TestCase):
    def test_nonexistent_card_context_rejected(self):
        lib_script = card(
            {"Auxiliary.EnableBESRemove": fndef(step({"node": "Invoke",
              "obj": name("e1"), "method": "SetOperation",
              "args": [{"node": "Field", "obj": name("Auxiliary"),
                        "name": "RemoveOperation"}]})),
             "Auxiliary.RemoveOperation": fndef(destroy_step())},
            kind="lib", path="script/utility.lua",
            top_body={"node": "Block", "body": [
                {"node": "Assign", "targets": [name("Auxiliary")],
                 "values": [{"node": "TableLit", "entries": []}]}]})
        card_script = card({"s.init": fndef(step(call(
            "aux", "EnableBESRemove", name("c"))))})
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
            db = Path(td) / "x.sqlite3"
            conn = sqlite3.connect(db)
            conn.execute("create table v2_script(path text,json text)")
            conn.execute("insert into v2_script values (?,?)",
                         (card_script["source"]["path"],
                          json.dumps(card_script)))
            conn.commit()
            conn.close()

            def load(p):
                hit = sqlite3.connect(db).execute(
                    "SELECT json FROM v2_script WHERE path=?", (p,)).fetchone()
                return json.loads(hit[0]) if hit else None

            reg = {"src": card_script["source"]["path"] + "#s.init",
                   "consumer": "aux.EnableBESRemove",
                   "ptr": "/functions/s.init/body/body/0/expr/callee"}
            validate_lib_context(lib_script, reg,
                                 "Auxiliary.RemoveOperation", load)
            reg.update(src="script/NONEXISTENT.lua#fake",
                       ptr="/NONEXISTENT/REFERENCE")
            with self.assertRaises(AssertionError):
                validate_lib_context(lib_script, reg,
                                     "Auxiliary.RemoveOperation", load)


if __name__ == "__main__":
    unittest.main()
