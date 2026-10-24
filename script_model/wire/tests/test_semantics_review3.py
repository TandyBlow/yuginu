# -*- coding: utf-8 -*-
"""S1 三轮复核回归：控制流绑定/verifier 归属证明/跨库 pass-through。"""
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

from .semantics_fixtures import (card, destroy_step, effect, fndef, name,
                                 rows_by_function, step)
from .test_receiver_provenance import assign, call, reassign

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "docs" / "wire"))
from verify_semantics_v1 import check_against_v2  # noqa: E402


def _row(script, fn):
    return rows_by_function(script)[fn][0]


class ControlFlowBindingTests(unittest.TestCase):
    def test_loop_variable_shadow(self):
        loop = {"node": "ForInStep", "targets": ["s"],
                "iter_exprs": [{"node": "Call", "callee": name("ipairs"),
                                "args": [name("cfg")]}],
                "body": {"node": "Block", "body": [step(call("s", "destroy"))]}}
        script = card({"s.op": fndef(loop, params=("e",)),
                       "s.destroy": fndef(destroy_step())},
                      effects=[effect({"operation": "fn/s.op"})])
        self.assertEqual(_row(script, "s.destroy")["effect_attribution"]
                         ["status"], "unattributed")

    def test_sibling_branch_leak(self):
        getid = {"node": "Call", "callee": name("GetID"), "args": []}
        branch = {"node": "IfStep", "branches": [{
            "cond": name("flag"),
            "body": {"node": "Block", "body": [reassign(["s"], [getid])]}}],
            "orelse": {"node": "Block", "body": [step(call("s", "destroy"))]}}
        script = card({"s.op": fndef(assign(["s"], [name("cfg")]), branch,
                                     params=("e",)),
                       "s.destroy": fndef(destroy_step())},
                      effects=[effect({"operation": "fn/s.op"})])
        self.assertEqual(_row(script, "s.destroy")["effect_attribution"]
                         ["status"], "unattributed")

    def test_argument_call_is_scanned(self):
        script = card({"s.op": fndef(
            step(call("Duel", "Hint", name("HINT_CARD"), name("tp"),
                      call("s", "destroy"))), params=("e", "tp")),
            "s.destroy": fndef(destroy_step())},
            effects=[effect({"operation": "fn/s.op"})])
        row = _row(script, "s.destroy")
        self.assertEqual(row["effect_attribution"]["status"], "attributed")
        self.assertIn("/args/2/callee",
                      row["effect_attribution"]["entries"][0]["evidence"][0])


class ProofValidationTests(unittest.TestCase):
    def _check(self, script, row):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
            db = Path(td) / "x.sqlite3"
            conn = sqlite3.connect(db)
            conn.execute("create table v2_script(path text,json text)")
            conn.execute("insert into v2_script values (?,?)",
                         (script["source"]["path"], json.dumps(script)))
            conn.commit()
            conn.close()
            check_against_v2([row], db)

    def two_hop_script(self):
        return card({"s.op": fndef(step(call("s", "middle"))),
                     "s.middle": fndef(step(call("s", "destroy"))),
                     "s.destroy": fndef(destroy_step())},
                    effects=[effect({"operation": "fn/s.op"})])

    def test_valid_two_hop_chain_accepted(self):
        script = self.two_hop_script()
        self._check(script, _row(script, "s.destroy"))  # 不得抛

    def test_in_bounds_but_unjustified_effect_rejected(self):
        script = card({"s.op": fndef(destroy_step(), params=("e",))},
                      effects=[{"node": "E", "handlers": {}} for _ in range(5)]
                      + [effect({"operation": "fn/s.op"})])
        row = _row(script, "s.op")
        self.assertEqual(row["effect_attribution"]["entries"][0]
                         ["effect_index"], 5)
        row["effect_attribution"]["entries"][0]["effect_index"] = 0
        with self.assertRaises(AssertionError):
            self._check(script, row)

    def test_reordered_hops_rejected(self):
        script = self.two_hop_script()
        row = _row(script, "s.destroy")
        entry = row["effect_attribution"]["entries"][0]
        entry["evidence"] = list(reversed(entry["evidence"]))
        with self.assertRaises(AssertionError):
            self._check(script, row)

    def test_middle_hop_substitution_rejected(self):
        # 端点不动、仅换中段跳：首跳/origin 检查抓不住，相邻跳断言承重
        script = card({"s.op": fndef(step(call("s", "mid1"))),
                       "s.mid1": fndef(step(call("s", "mid2")),
                                       step(call("s", "decoy"))),
                       "s.mid2": fndef(step(call("s", "destroy"))),
                       "s.decoy": fndef(step(call("Duel", "Hint", name("x")))),
                       "s.destroy": fndef(destroy_step())},
                      effects=[effect({"operation": "fn/s.op"})])
        row = _row(script, "s.destroy")
        ev = row["effect_attribution"]["entries"][0]["evidence"]
        row["effect_attribution"]["entries"][0]["evidence"] = [
            ev[0], ev[1].replace("/body/0/", "/body/1/"), ev[2]]
        with self.assertRaises(AssertionError):
            self._check(script, row)


class LibPassThroughTests(unittest.TestCase):
    def test_aux_call_connects_lib_context(self):
        from script_model.wire.attribution import build_context, conclude
        from script_model.wire.semantics import _attach_lib_context, _records
        card_script = card({"s.init": fndef(step(call(
            "aux", "EnableBESRemove", name("c"))))})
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
        card_ctx = build_context(card_script)
        aux_uses = [{"card": card_script["source"]["path"], "fn": e["src"],
                     "ptr": e["ptr"], "consumer": e["consumer"]}
                    for e in card_ctx["edges"]
                    if e["mechanism"] == "aux_call"]
        self.assertEqual(len(aux_uses), 1)
        lib_ctx = build_context(lib_script)
        lib_rows = [conclude(lib_ctx, r) for r in _records(lib_script)]
        _attach_lib_context(lib_ctx, lib_rows, aux_uses)
        contexts = [g for r in lib_rows
                    if r["function"] == "Auxiliary.RemoveOperation"
                    for g in r["registrations"]
                    if g["mechanism"] == "lib_pass_through"]
        self.assertEqual(len(contexts), 1)
        self.assertEqual(contexts[0]["consumer"], "aux.EnableBESRemove")


if __name__ == "__main__":
    unittest.main()
