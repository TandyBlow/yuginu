# -*- coding: utf-8 -*-
"""赋值目标下标表达式的证据指针：真实目标下标 + obj/key 子位（P2 回归）。
box[s.destroy()]=1 型指针须可被独立 verifier 逐段回查。"""
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

from .semantics_fixtures import (card, destroy_step, effect, fndef, name,
                                 rows_by_function)
from .test_receiver_provenance import call

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "docs" / "wire"))
from verify_semantics_bindings import resolve as vresolve  # noqa: E402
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


def _dyn(obj, key):
    return {"node": "DynIndex", "obj": obj, "key": key}


def _assign_stmt(targets, values):
    return {"node": "Assign", "targets": targets, "values": values}


class AssignmentTargetPointerTests(unittest.TestCase):
    def test_dynamic_key_pointer_round_trips(self):
        script = card({"s.op": fndef(_assign_stmt(
            [_dyn(name("box"), call("s", "destroy"))],
            [{"node": "Lit", "value": 1}])),
            "s.destroy": fndef(destroy_step())},
            effects=[effect({"operation": "fn/s.op"})])
        row = rows_by_function(script)["s.destroy"][0]
        self.assertEqual(row["effect_attribution"]["status"], "attributed")
        ptr = row["effect_attribution"]["entries"][0]["evidence"][0]
        self.assertEqual(ptr,
                         "/functions/s.op/body/body/0/targets/0/key/callee")
        callee = vresolve(script, ptr)  # 独立回查：callee 位且指向本行函数
        self.assertEqual(callee["node"], "Field")
        self.assertEqual(callee["obj"]["id"] + "." + callee["name"],
                         "s.destroy")
        _check(script, row)

    def test_multi_target_indices_are_real(self):
        # 目标 0 为裸名、目标 1 为 DynIndex：obj/key 两子位均须用真实下标 1
        script = card({"s.op": fndef(_assign_stmt(
            [name("a"), _dyn(call("s", "first"), call("s", "destroy"))],
            [{"node": "Lit", "value": 1}, {"node": "Lit", "value": 2}])),
            "s.first": fndef(destroy_step()),
            "s.destroy": fndef(destroy_step())},
            effects=[effect({"operation": "fn/s.op"})])
        rows = rows_by_function(script)
        for fn, sub in (("s.destroy", "key"), ("s.first", "obj")):
            row = rows[fn][0]
            self.assertEqual(row["effect_attribution"]["status"], "attributed")
            ptr = row["effect_attribution"]["entries"][0]["evidence"][0]
            self.assertEqual(ptr, "/functions/s.op/body/body/0/targets/1/"
                             + sub + "/callee")
            vresolve(script, ptr)  # 旧占位路径在此抛 ValueError
            _check(script, row)


if __name__ == "__main__":
    unittest.main()
