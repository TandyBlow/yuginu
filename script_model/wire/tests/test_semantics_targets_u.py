# -*- coding: utf-8 -*-
"""S2 二轮整改：U01-U03 绑定时点/命名空间、U04 别名冻结、U05 派生全字段
比对、U06 缺参放行。夹具对齐 semantics-s2-review-db6c864.md。"""
import copy
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

from .semantics_fixtures import card, effect, fndef, inv, name, step
from .test_receiver_provenance import assign, call
from .test_semantics_targets import DECK, rows_of, sel

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "docs" / "wire"))
from verify_semantics_targets import check_row  # noqa: E402

GETID_NONE = {"node": "Lit", "value": None}


def op_script(*body):
    return card({"s.op": fndef(*body, params=("e", "tp"))},
                effects=[effect({"operation": "fn/s.op"})])


def destroy(arg):
    return step(call("Duel", "Destroy", arg))


def destroys(doc):
    return [r["_row"] for r in rows_of(doc) if r["atom_type"] == "DESTROY"]


class RemainingGapTests(unittest.TestCase):
    def test_u01_while_condition_stale_source(self):
        loop = {"node": "WhileStep",
                "cond": call("Duel", "Destroy", name("g")),
                "body": {"node": "Block",
                         "body": [assign(["g"], [name("cfg")])]}}
        row = destroys(op_script(assign(["g"], [sel(DECK)]), loop))[0]
        self.assertEqual(row["origin"], "unknown")
        self.assertEqual(row["unknown_reason"], "loop_rebind")

    def test_u02_implicit_nil_write(self):
        loop = {"node": "WhileStep", "cond": name("cond"),
                "body": {"node": "Block", "body": [
                    destroy(name("g")),
                    assign(["x", "g"], [name("cfg")])]}}
        row = destroys(op_script(assign(["g"], [sel(DECK)]), loop))[0]
        self.assertEqual(row["origin"], "unknown")
        self.assertEqual(row["unknown_reason"], "loop_rebind")
        self.assertEqual(row["origin"], "unknown")
        self.assertEqual(row["unknown_reason"], "loop_rebind")

    def test_u03_loop_namespace_shadow(self):
        loop = {"node": "ForInStep", "targets": ["_", "Duel"],
                "iter_exprs": [{"node": "Call", "callee": name("ipairs"),
                                "args": [name("cfg")]}],
                "body": {"node": "Block", "body": [
                    assign(["g"], [call("Duel", "GetFirstTarget")]),
                    destroy(name("g"))]}}
        row = destroys(op_script(loop))[0]
        self.assertEqual(row["origin"], "unknown")
        self.assertEqual(row["unknown_reason"], "shadowed_namespace")

    def test_u04_alias_source_snapshot(self):
        doc = op_script(assign(["g"], [sel(DECK)]),
                        assign(["h"], [name("g")]),
                        assign(["g"], [sel(DECK)]),
                        destroy(name("h")))
        row = destroys(doc)[0]
        self.assertEqual(row["witnesses"],
                         ["/functions/s.op/body/body/0/values/0"])


class VerifierGapTests(unittest.TestCase):
    def _checked(self, script, row):
        try:
            check_row(script, row, {}, {"function": row["function"]})
            return True
        except AssertionError:
            return False

    def test_c01_valid_derived_row_accepted(self):
        doc = op_script(assign(["g"], [sel(DECK)]),
                        assign(["tc"], [inv(name("g"), "GetFirst")]),
                        destroy(name("tc")))
        row = destroys(doc)[0]
        self.assertTrue(self._checked(doc, row))

    def test_u05_derivation_pointer_forgery(self):
        doc = op_script(assign(["g"], [sel(DECK)]),
                        assign(["tc"], [inv(name("g"), "GetFirst")]),
                        destroy(name("tc")))
        row = destroys(doc)[0]
        forged = copy.deepcopy(row)
        forged["derivations"][0]["ptrs"] = [forged["target_ptr"]]
        self.assertFalse(self._checked(doc, forged))

    def test_u06_missing_argument_accepted(self):
        doc = op_script(destroy(None))
        doc["functions"]["s.op"]["body"]["body"][0]["expr"]["args"] = []
        row = destroys(doc)[0]
        self.assertEqual(row["unknown_reason"], "missing_argument")
        self.assertIsNone(row.get("target_ptr"))
        self.assertTrue(self._checked(doc, row))


if __name__ == "__main__":
    unittest.main()
