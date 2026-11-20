# -*- coding: utf-8 -*-
"""S1b 六机制正例（A-F，S1a 冻结表口径）+ 双证据/多入口口径。"""
import unittest

from .semantics_fixtures import (card, destroy_step, effect, field, fndef,
                                 inv, name, rows_by_function, self_top, step)
from .test_receiver_provenance import assign, call


def _entries(row):
    return [(e["effect_index"], e["role"], sorted(e["mechanisms"]))
            for e in row["effect_attribution"]["entries"]]


class MechanismTests(unittest.TestCase):
    def test_a_dotted_call_inherits_entry_context(self):
        script = card({"s.op": fndef(step(call("s", "repop")), params=("e", "tp")),
                       "s.repop": fndef(destroy_step())},
                      effects=[effect({"operation": "fn/s.op"})])
        row = rows_by_function(script)["s.repop"][0]
        self.assertEqual(row["effect_attribution"]["status"], "attributed")
        self.assertEqual(_entries(row), [(0, "operation", ["call_chain"])])
        self.assertEqual(row["phase"]["value"], "operation")

    def test_b_setoperation_slot_overrides_referent_role(self):
        script = card({"s.target": fndef(
                            step(inv(name("e"), "SetOperation",
                                     field("s", "destroy"))),
                            params=("e", "tp")),
                       "s.destroy": fndef(destroy_step())},
                      effects=[effect({"target": "fn/s.target"})])
        row = rows_by_function(script)["s.destroy"][0]
        self.assertEqual(row["effect_attribution"]["status"], "attributed")
        self.assertEqual(_entries(row),
                         [(0, "operation", ["attr_registration"])])
        self.assertEqual(row["phase"]["value"], "operation")  # 不继承 target

    def test_c_change_chain_operation_only_proves_registration(self):
        script = card({"s.chop": fndef(
                            step(call("Duel", "ChangeChainOperation",
                                      name("ev"), field("s", "repop"))),
                            params=("e", "tp")),
                       "s.repop": fndef(destroy_step())},
                      effects=[effect({"operation": "fn/s.chop"})])
        row = rows_by_function(script)["s.repop"][0]
        self.assertEqual(row["effect_attribution"]["status"], "unattributed")
        self.assertEqual(row["unknown_reasons"],
                         ["runtime_replacement_target"])
        reg = row["registrations"][0]
        self.assertEqual(reg["mechanism"], "chain_operation_swap")
        self.assertEqual(reg["by"], [[0, "operation"]])

    def test_d_aux_factory_stays_candidate_and_untracked(self):
        aux = call("aux", "AddRitualProcGreater2", name("c"),
                   field("s", "extraop"))
        with_creation = card(
            {"s.init": fndef({"node": "LocalAssign", "span": 5,
                              "targets": [name("e1")], "values": [aux]}),
             "s.extraop": fndef(destroy_step())},
            effects=[effect({}, span=5, creation=aux)])
        row = rows_by_function(with_creation)["s.extraop"][0]
        self.assertEqual(row["effect_attribution"]["status"],
                         "attributed_candidate")
        self.assertEqual(_entries(row), [(0, None, ["aux_factory"])])
        self.assertEqual(row["phase"]["reason"], "slot_semantics_undeclared")
        untracked = card(
            {"s.init": fndef({"node": "LocalAssign", "span": 5,
                              "targets": [name("e1")], "values": [aux]}),
             "s.extraop": fndef(destroy_step())})
        row = rows_by_function(untracked)["s.extraop"][0]
        self.assertEqual(row["effect_attribution"]["status"], "unattributed")
        self.assertEqual(row["unknown_reasons"],
                         ["aux_created_effect_untracked"])

    def test_e_closure_keeps_lexical_location_semantics_unknown(self):
        closure = {"node": "FuncLit", "params": [], "varargs": False,
                   "body": {"node": "Block", "body": [destroy_step()]}}
        script = card({"s.init": fndef(step(call("s", "activate")),
                                       params=("e", "tp")),
                       "s.activate": fndef({"node": "LocalAssign", "span": 3,
                                            "targets": [name("f")],
                                            "values": [closure]})},
                      effects=[effect({"operation": "fn/s.init"})])
        row = rows_by_function(script)["s.activate"][0]
        self.assertTrue(row["closure_lexical"])
        self.assertEqual(row["effect_attribution"]["status"], "unattributed")
        self.assertEqual(row["unknown_reasons"], ["closure_returned"])

    def test_f_lib_definition_records_context_edges(self):
        script = card({"Auxiliary.RemoveOp": fndef(destroy_step()),
                       "Auxiliary.Wrapper": fndef(step(
                           call("Duel", "EnableBESRemove",
                                field("Auxiliary", "RemoveOp"))))},
                      kind="lib", path="script/utility.lua", top_body=
                      {"node": "Block", "body": []})
        row = rows_by_function(script)["Auxiliary.RemoveOp"][0]
        self.assertEqual(row["effect_attribution"]["status"], "unattributed")
        self.assertEqual(row["unknown_reasons"], ["lib_definition"])
        self.assertEqual(row["registrations"][0]["consumer"],
                         "Duel.EnableBESRemove")

    def test_dual_evidence_entry_and_multi_entry_roles(self):
        # 同 entry 双证据（direct+call_chain）；跨 entry 同 role 不判冲突
        script = card({"s.op": fndef(step(call("s", "repop")),
                                     params=("e", "tp")),
                       "s.repop": fndef(destroy_step())},
                      effects=[effect({"operation": "fn/s.op"}),
                               effect({"operation": "fn/s.repop"})])
        row = rows_by_function(script)["s.repop"][0]
        self.assertEqual(row["effect_attribution"]["status"],
                         "multi_attributed")
        self.assertEqual(_entries(row),
                         [(0, "operation", ["call_chain"]),
                          (1, "operation", ["direct"])])
        self.assertEqual(row["phase"]["value"], "operation")

    def test_top_level_entry_reason_when_only_top_calls(self):
        script = card({"s.repop": fndef(destroy_step())},
                      top_body=self_top(step(call("s", "repop"))))
        row = rows_by_function(script)["s.repop"][0]
        self.assertEqual(row["effect_attribution"]["status"], "unattributed")
        self.assertEqual(row["unknown_reasons"], ["top_level"])


if __name__ == "__main__":
    unittest.main()
