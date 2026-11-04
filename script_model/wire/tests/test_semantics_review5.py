# -*- coding: utf-8 -*-
"""S1 五轮复核回归：伪造 entry 独立拒收（根遮蔽/闭包/接收者改写/字段
失效/锚定/工厂实参）+ 正控制（锚定链/分支·orelse 位/工厂候选放行）。"""
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

from .semantics_fixtures import (card, destroy_step, effect, field, fndef,
                                 inv, name, rows_by_function, self_top, step)
from .test_receiver_provenance import assign, call, if_step

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "docs" / "wire"))
from verify_semantics_v1 import check_against_v2  # noqa: E402

GETID = {"node": "Call", "callee": {"node": "Name", "id": "GetID"}, "args": []}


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


def _forged(row, role, mechanism, evidence, effect_index=0):
    row["effect_attribution"] = {"status": "attributed", "entries": [{
        "effect_index": effect_index, "role": role,
        "mechanisms": [mechanism], "evidence": list(evidence)}],
        "resolution_complete": True}
    row["phase"] = {"value": role, "reason": None}
    row["unknown_reasons"] = []
    return row


class ForgedEntryRejectionTests(unittest.TestCase):
    def _reject(self, script, fn, role, mechanism, evidence):
        row = rows_by_function(script)[fn][0]
        self.assertEqual(row["effect_attribution"]["status"], "unattributed")
        with self.assertRaises(AssertionError):
            _check(script, _forged(row, role, mechanism, evidence))

    def test_shadowed_root_call_edge_rejected(self):
        script = card({"s.op": fndef(assign(["s"], [name("cfg")]),
                                     step(call("s", "destroy"))),
                       "s.destroy": fndef(destroy_step())},
                      effects=[effect({"operation": "fn/s.op"})])
        self._reject(script, "s.destroy", "operation", "call_chain",
                     ["/functions/s.op/body/body/1/expr/callee"])

    def test_uncalled_closure_edge_rejected(self):
        closure = {"node": "FuncLit", "params": [], "varargs": False,
                   "body": {"node": "Block",
                            "body": [step(call("s", "destroy"))]}}
        script = card({"s.op": fndef(assign(["cb"], [closure])),
                       "s.destroy": fndef(destroy_step())},
                      effects=[effect({"operation": "fn/s.op"})])
        self._reject(script, "s.destroy", "operation", "call_chain",
                     ["/functions/s.op/body/body/0/values/0/body/body"
                      "/0/expr/callee"])

    def _attr_card(self, *target_body):
        return card({"s.target": fndef(*target_body, params=("e",)),
                     "s.destroy": fndef(destroy_step())},
                    effects=[effect({"target": "fn/s.target"})])

    def test_receiver_rebound_registration_rejected(self):
        self._reject(self._attr_card(
            assign(["e"], [name("other")]),
            step(inv(name("e"), "SetOperation", field("s", "destroy")))),
            "s.destroy", "operation", "attr_registration",
            ["/functions/s.target/body/body/1/expr/args/0"])

    def test_shadowed_registration_arg_rejected(self):
        self._reject(self._attr_card(
            assign(["s"], [name("cfg")]),
            step(inv(name("e"), "SetOperation", field("s", "destroy")))),
            "s.destroy", "operation", "attr_registration",
            ["/functions/s.target/body/body/1/expr/args/0"])

    def test_top_rebound_root_rejected(self):
        script = card({"s.op": fndef(step(call("s", "destroy"))),
                       "s.destroy": fndef(destroy_step())},
                      effects=[effect({"operation": "fn/s.op"})],
                      top_body=self_top(assign(["s"], [name("cfg")])))
        self._reject(script, "s.destroy", "operation", "call_chain",
                     ["/functions/s.op/body/body/0/expr/callee"])

    def test_scoped_top_rebind_rejected(self):
        # flat 预载视角 s=self（分支内 GetID 为终值）；位置化重放后 s=other，
        # 生产函数初值即遮蔽——伪造须被重放视角拒绝
        script = card({"s.op": fndef(step(call("s", "destroy"))),
                       "s.destroy": fndef(destroy_step())},
                      effects=[effect({"operation": "fn/s.op"})],
                      top_body=self_top(if_step([assign(["s"], [GETID])])))
        self._reject(script, "s.destroy", "operation", "call_chain",
                     ["/functions/s.op/body/body/0/expr/callee"])

    def test_dead_field_reference_rejected(self):
        script = card({"s.op": fndef(
            {"node": "Assign", "targets": [field("s", "destroy")],
             "values": [name("other")]},
            step(call("s", "destroy"))),
            "s.destroy": fndef(destroy_step())},
            effects=[effect({"operation": "fn/s.op"})])
        self._reject(script, "s.destroy", "operation", "call_chain",
                     ["/functions/s.op/body/body/1/expr/callee"])

    def _anchored_card(self, *reg_body):
        return card({"s.reg": fndef(*reg_body, params=("e", "tp")),
                     "s.x": fndef(step(call("s", "gotcha")),
                                  params=("e", "tp")),
                     "s.gotcha": fndef(destroy_step())},
                    effects=[effect({"target": "fn/s.reg"})])

    def test_anchored_receiver_rebound_origin_rejected(self):
        self._reject(self._anchored_card(
            assign(["e"], [name("other")]),
            step(inv(name("e"), "SetOperation", field("s", "x")))),
            "s.gotcha", "target", "call_chain",
            ["/functions/s.x/body/body/0/expr/callee"])

    def test_anchored_shadowed_arg_origin_rejected(self):
        self._reject(self._anchored_card(
            assign(["s"], [name("cfg")]),
            step(inv(name("e"), "SetOperation", field("s", "x")))),
            "s.gotcha", "target", "call_chain",
            ["/functions/s.x/body/body/0/expr/callee"])

    def test_aux_factory_foreign_arg_rejected(self):
        aux = call("aux", "AddRitualProcGreater2", name("c"),
                   field("s", "extraop"))
        script = card({"s.init": fndef({"node": "LocalAssign", "span": 5,
                                        "targets": [name("e1")],
                                        "values": [aux]}),
                       "s.extraop": fndef(destroy_step()),
                       "s.other": fndef(destroy_step())},
                      effects=[effect({}, span=5, creation=aux)])
        ptr = rows_by_function(script)["s.extraop"][0][
            "effect_attribution"]["entries"][0]["evidence"][0]
        self._reject(script, "s.other", None, "aux_factory", [ptr])


class GenuineEntryAcceptanceTests(unittest.TestCase):
    def _accept(self, script, fn, status="attributed"):
        row = rows_by_function(script)[fn][0]
        self.assertEqual(row["effect_attribution"]["status"], status)
        _check(script, row)  # 真实行必须放行

    def test_call_chain_and_registration_rows_pass(self):
        self._accept(card({"s.op": fndef(step(call("s", "repop")),
                                         params=("e", "tp")),
                           "s.repop": fndef(destroy_step())},
                          effects=[effect({"operation": "fn/s.op"})]),
                     "s.repop")
        self._accept(card({"s.target": fndef(step(inv(
            name("e"), "SetOperation", field("s", "destroy"))),
            params=("e", "tp")),
            "s.destroy": fndef(destroy_step())},
            effects=[effect({"target": "fn/s.target"})]), "s.destroy")

    def test_chain_through_anchored_origin_passes(self):
        self._accept(card({
            "s.target": fndef(step(inv(name("e"), "SetOperation",
                                       field("s", "mid"))), params=("e", "tp")),
            "s.mid": fndef(step(call("s", "repop")), params=("e", "tp")),
            "s.repop": fndef(destroy_step())},
            effects=[effect({"target": "fn/s.target"})]), "s.repop")

    def test_control_flow_position_ptrs_pass(self):
        # 池内主形态：If 分支/后序分支/orelse 中的注册证据（前序分支有写入）
        reg = step(inv(name("e"), "SetOperation", field("s", "destroy")))
        for body in (if_step([reg]),
                     if_step([assign(["x"], [name("v")])], [reg]),
                     if_step([assign(["x"], [name("v")])], orelse=[reg])):
            self._accept(card({"s.target": fndef(body, params=("e", "tp")),
                               "s.destroy": fndef(destroy_step())},
                              effects=[effect({"target": "fn/s.target"})]),
                         "s.destroy")

    def test_aux_candidate_row_passes(self):
        aux = call("aux", "AddRitualProcGreater2", name("c"),
                   field("s", "extraop"))
        self._accept(card(
            {"s.init": fndef({"node": "LocalAssign", "span": 5,
                              "targets": [name("e1")], "values": [aux]}),
             "s.extraop": fndef(destroy_step())},
            effects=[effect({}, span=5, creation=aux)]),
            "s.extraop", status="attributed_candidate")


if __name__ == "__main__":
    unittest.main()
