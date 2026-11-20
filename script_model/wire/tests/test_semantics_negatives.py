# -*- coding: utf-8 -*-
"""S1b 负例：保守丢失不误认（根遮蔽/重绑/块内同名/形参遮蔽/接收者改写/
ambiguous_anchor/动态 callee）+ 主键 (path,site,atom_type) 身份。"""
import unittest

from .semantics_fixtures import (card, destroy_step, effect, field, fndef,
                                 inv, name, rows_by_function, self_top, step)
from .test_receiver_provenance import assign, call
from script_model.wire.references import (SHADOWED, card_context, root_state)
from script_model.wire.scanner import scan_edges


def _shadow(branch_body):
    return {"node": "IfStep", "span": 4, "branches": [
        {"cond": name("flag"),
         "body": {"node": "Block", "body": list(branch_body)}}]}


class RootResolutionNegatives(unittest.TestCase):
    def test_local_rebinding_of_root_shadows_all_refs(self):
        script = card({"s.op": fndef(
            assign(["s"], [field("cfg", "value")]),
            step(call("s", "repop")), params=("e", "tp")),
            "s.repop": fndef(destroy_step())})
        edges, _ = scan_edges(script)
        self.assertEqual([e for e in edges if e["dst"] == "s.repop"], [])
        row = rows_by_function(script)["s.repop"][0]
        self.assertEqual(row["effect_attribution"]["status"], "unattributed")

    def test_top_level_rebinding_shadows(self):
        script = card({"s.op": fndef(step(call("s", "repop"))),
                       "s.repop": fndef(destroy_step())},
                      top_body=self_top(assign(["s"], [name("cfg")])))
        keys, top, _assigns, _params = card_context(script)
        self.assertEqual(root_state("s", top, keys), SHADOWED)
        edges, _ = scan_edges(script)
        self.assertEqual([e for e in edges if e["dst"] == "s.repop"], [])

    def test_block_local_same_name_is_conservatively_lost(self):
        script = card({"s.op": fndef(
            _shadow([assign(["s"], [field("cfg", "value")])]),
            step(call("s", "repop")), params=("e", "tp")),
            "s.repop": fndef(destroy_step())})
        edges, _ = scan_edges(script)
        self.assertEqual([e for e in edges if e["dst"] == "s.repop"], [])

    def test_param_shadows_root(self):
        script = card({"s.op": fndef(step(call("s", "repop")),
                                     params=("s", "tp")),
                       "s.repop": fndef(destroy_step())})
        edges, _ = scan_edges(script)
        self.assertEqual([e for e in edges if e["dst"] == "s.repop"], [])


class RegistrationNegatives(unittest.TestCase):
    def test_receiver_rebound_breaks_anchor(self):
        script = card({"s.target": fndef(
            assign(["e"], [name("other")]),
            step(inv(name("e"), "SetOperation", field("s", "destroy"))),
            params=("e", "tp")),
            "s.destroy": fndef(destroy_step())},
            effects=[effect({"target": "fn/s.target"})])
        row = rows_by_function(script)["s.destroy"][0]
        self.assertEqual(row["effect_attribution"]["status"], "unattributed")
        self.assertIn("receiver_unresolved", row["unknown_reasons"])
        self.assertEqual(row["registrations"][0]["why"],
                         "receiver_unresolved")

    def test_ambiguous_anchor_never_picks_first(self):
        script = card({"s.target": fndef(
            step(inv(name("e"), "SetOperation", field("s", "destroy"))),
            params=("e", "tp")),
            "s.destroy": fndef(destroy_step())},
            effects=[effect({"target": "fn/s.target"}, span=1),
                     effect({"target": "fn/s.target"}, span=2)])
        row = rows_by_function(script)["s.destroy"][0]
        self.assertEqual(row["effect_attribution"]["status"], "unattributed")
        self.assertEqual(row["unknown_reasons"][0], "ambiguous_anchor")

    def test_dynamic_callee_clears_resolution_completeness(self):
        dyn = {"node": "Call",
               "callee": {"node": "DynIndex", "obj": name("t"),
                          "key": name("i")}, "args": []}
        script = card({"s.op": fndef(step(dyn), destroy_step(),
                                     params=("e", "tp"))},
                      effects=[effect({"operation": "fn/s.op"})])
        _edges, dynamic = scan_edges(script)
        self.assertGreater(dynamic, 0)
        row = [r for rs in rows_by_function(script).values() for r in rs][0]
        self.assertFalse(row["effect_attribution"]["resolution_complete"])


class RowIdentityTests(unittest.TestCase):
    def test_shared_site_records_keep_atom_type_identity(self):
        send = step(call("Duel", "SendtoHand", name("g"),
                         {"node": "ConstRef", "name": "REASON_EFFECT"}))
        script = card({"s.op": fndef(send, params=("e", "tp"))},
                      effects=[effect({"operation": "fn/s.op"})])
        rows = [r for rs in rows_by_function(script).values() for r in rs]
        kinds = {r["atom_type"] for r in rows}
        self.assertEqual(kinds, {"SEARCH", "SEND_TO_HAND"})
        keys = {(r["path"], r["site"], r["atom_type"]) for r in rows}
        self.assertEqual(len(keys), len(rows))  # 同 site 双记录键不撞
        self.assertEqual(len({(r["path"], r["site"]) for r in rows}), 1)


if __name__ == "__main__":
    unittest.main()
