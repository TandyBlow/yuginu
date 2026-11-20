# -*- coding: utf-8 -*-
"""S1 复核二轮反例回归：误造调用边/锚证明不足/截断契约（reviewer 夹具）。"""
import unittest

from .semantics_fixtures import (card, destroy_step, effect, field, fndef,
                                 inv, name, rows_by_function, step)
from .test_receiver_provenance import assign, call
from script_model.wire.chains import DEPTH_CAP


def _row(script, fn):
    return rows_by_function(script)[fn][0]


class Review2Tests(unittest.TestCase):
    def test_uncalled_closure_does_not_create_call_edge(self):
        closure = {"node": "FuncLit", "params": [], "varargs": False,
                   "body": {"node": "Block",
                            "body": [step(call("s", "destroy"))]}}
        script = card({"s.op": fndef(assign(["cb"], [closure]),
                                     params=("e",)),
                       "s.destroy": fndef(destroy_step())},
                      effects=[effect({"operation": "fn/s.op"})])
        row = _row(script, "s.destroy")
        self.assertEqual(row["effect_attribution"]["status"], "unattributed")

    def test_future_getid_does_not_retrovalidate_earlier_call(self):
        getid = {"node": "Call", "callee": name("GetID"), "args": []}
        script = card({"s.op": fndef(assign(["s"], [name("cfg")]),
                                     step(call("s", "destroy")),
                                     assign(["s"], [getid]), params=("e",)),
                       "s.destroy": fndef(destroy_step())},
                      effects=[effect({"operation": "fn/s.op"})])
        row = _row(script, "s.destroy")
        self.assertEqual(row["effect_attribution"]["status"], "unattributed")

    def test_function_field_rebinding_invalidates_key(self):
        script = card({"s.op": fndef(
            {"node": "Assign", "targets": [field("s", "destroy")],
             "values": [name("other")]},
            step(call("s", "destroy")), params=("e",)),
            "s.destroy": fndef(destroy_step())},
            effects=[effect({"operation": "fn/s.op"})])
        row = _row(script, "s.destroy")
        self.assertEqual(row["effect_attribution"]["status"], "unattributed")

    def test_non_first_param_receiver_is_not_current_effect(self):
        script = card({"s.target": fndef(
            step(inv(name("re"), "SetOperation", field("s", "destroy"))),
            params=("e", "tp", "eg", "ep", "ev", "re")),
            "s.destroy": fndef(destroy_step())},
            effects=[effect({"target": "fn/s.target"})])
        row = _row(script, "s.destroy")
        self.assertEqual(row["effect_attribution"]["status"], "unattributed")
        self.assertIn("receiver_unresolved", row["unknown_reasons"])

    def test_creation_anchor_requires_node_equality(self):
        aux = call("aux", "AddRitualProcGreater2", name("c"),
                   field("s", "destroy"))
        script = card({"s.init": fndef(
            {"node": "LocalAssign", "span": 5, "targets": [name("r")],
             "values": [aux]}),
            "s.destroy": fndef(destroy_step())},
            effects=[effect({}, span=5,
                            creation=call("Effect", "CreateEffect",
                                          name("other")))])
        row = _row(script, "s.destroy")
        self.assertEqual(row["effect_attribution"]["status"], "unattributed")
        self.assertIn("aux_created_effect_untracked", row["unknown_reasons"])

    def test_registered_operation_propagates_to_called_helper(self):
        script = card({"s.target": fndef(
            step(inv(name("e"), "SetOperation", field("s", "middle"))),
            params=("e",)),
            "s.middle": fndef(step(call("s", "destroy"))),
            "s.destroy": fndef(destroy_step())},
            effects=[effect({"target": "fn/s.target"})])
        row = _row(script, "s.destroy")
        self.assertEqual(row["effect_attribution"]["status"], "attributed")
        entry = row["effect_attribution"]["entries"][0]
        self.assertEqual((entry["effect_index"], entry["role"],
                          entry["mechanisms"]), (0, "operation",
                                                 ["call_chain"]))
        self.assertEqual(row["phase"]["value"], "operation")

    def test_bare_name_call_to_function_key(self):
        script = card({"op": fndef(step({"node": "Call",
                                         "callee": name("destroy"),
                                         "args": []})),
                       "destroy": fndef(destroy_step())},
                      effects=[effect({"operation": "fn/op"})])
        row = _row(script, "destroy")
        self.assertEqual(row["effect_attribution"]["status"], "attributed")
        self.assertEqual(row["phase"]["value"], "operation")

    def test_depth_cap_truncation_is_surfaced_not_silent(self):
        functions = {"s.f0": fndef(destroy_step())}
        for i in range(1, DEPTH_CAP + 2):
            functions[f"s.f{i}"] = fndef(step(call("s", f"f{i - 1}")))
        script = card(functions,
                      effects=[effect({"operation": f"fn/s.f{DEPTH_CAP + 1}"})])
        row = _row(script, "s.f0")
        self.assertEqual(row["effect_attribution"]["status"], "unattributed")
        self.assertEqual(row["unknown_reasons"][0], "chain_truncated")
        self.assertTrue(row["chain_truncated"])
        self.assertFalse(row["effect_attribution"]["resolution_complete"])


if __name__ == "__main__":
    unittest.main()
