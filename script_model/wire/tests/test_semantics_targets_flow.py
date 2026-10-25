# -*- coding: utf-8 -*-
"""S2 绑定时序与 legacy 复算：重绑不残留旧见证、循环写入降级、
SEARCH legacy 三元组独立复算与显式非 DECK 不落 SEARCH。"""
import unittest

from .semantics_fixtures import card, effect, fndef, name, step
from .test_receiver_provenance import assign, call, if_step
from .test_semantics_targets import LIT0, LIT1, rows_of, sel

DECK = {"node": "ConstRef", "name": "LOCATION_DECK"}
HAND = {"node": "ConstRef", "name": "LOCATION_HAND"}


class BindingTimingTests(unittest.TestCase):
    def test_rebind_uses_new_source_without_stale_witness(self):
        script = card({"s.op": fndef(
            assign(["g"], [sel(DECK)]),
            step(call("Duel", "Destroy", name("g"))),
            assign(["g"], [sel(HAND)]),
            step(call("Duel", "Destroy", name("g"))), params=("e", "tp"))},
            effects=[effect({"operation": "fn/s.op"})])
        destroys = [r["_row"] for r in rows_of(script)
                    if r["atom_type"] == "DESTROY"]
        self.assertEqual([r["source_locations"] for r in destroys],
                         [["DECK"], ["HAND"]])
        self.assertEqual(len(destroys[1]["witnesses"]), 1)  # 旧见证不残留

    def test_same_region_rebind_replaces_scope_events(self):
        # 同名重绑且区域相同（同一描述符）：后用只见后一次绑定
        script = card({"s.op": fndef(
            assign(["g"], [sel(DECK)]),
            step(call("Duel", "Destroy", name("g"))),
            assign(["g"], [sel(DECK)]),
            step(call("Duel", "Destroy", name("g"))), params=("e", "tp"))},
            effects=[effect({"operation": "fn/s.op"})])
        destroys = [r["_row"] for r in rows_of(script)
                    if r["atom_type"] == "DESTROY"]
        self.assertEqual(destroys[0]["witnesses"],
                         ["/functions/s.op/body/body/0/values/0"])
        self.assertEqual(destroys[1]["witnesses"],
                         ["/functions/s.op/body/body/2/values/0"])

    def test_loop_first_bound_name_absent_after_loop(self):
        # walk 冻结语义：循环体内首绑名不入外层——循环后该名不存在
        loop = {"node": "WhileStep", "cond": name("c"),
                "body": {"node": "Block",
                         "body": [assign(["g"], [sel(DECK)])]}}
        script = card({"s.op": fndef(loop,
                                     step(call("Duel", "Destroy",
                                               name("g"))), params=("e",))},
                      effects=[effect({"operation": "fn/s.op"})])
        row = [r["_row"] for r in rows_of(script)
               if r["atom_type"] == "DESTROY"][0]
        self.assertEqual(row["origin"], "unknown")
        self.assertEqual(row["unknown_reason"], "unresolved_name")

    def test_loop_rebind_degrades_outer_binding(self):
        # 外层已有绑定、体内重写：0 次可进入 → 出构造降 UNKNOWN
        loop = {"node": "WhileStep", "cond": name("c"),
                "body": {"node": "Block",
                         "body": [assign(["g"], [sel(DECK)])]}}
        script = card({"s.op": fndef(
            assign(["g"], [sel({"node": "ConstRef",
                                "name": "LOCATION_HAND"})]),
            loop, step(call("Duel", "Destroy", name("g"))), params=("e",))},
            effects=[effect({"operation": "fn/s.op"})])
        row = [r["_row"] for r in rows_of(script)
               if r["atom_type"] == "DESTROY"][0]
        self.assertEqual(row["origin"], "unknown")
        self.assertEqual(row["unknown_reason"], "unresolved_binding")

    def test_use_inside_loop_body_is_resolved(self):
        loop = {"node": "WhileStep", "cond": name("c"),
                "body": {"node": "Block", "body": [
                    assign(["g"], [sel(DECK)]),
                    step(call("Duel", "Destroy", name("g")))]}}
        script = card({"s.op": fndef(loop, params=("e",))},
                      effects=[effect({"operation": "fn/s.op"})])
        row = [r["_row"] for r in rows_of(script)
               if r["atom_type"] == "DESTROY"][0]
        self.assertEqual(row["origin"], "select")
        self.assertEqual(row["source_locations"], ["DECK"])


class LegacySearchTests(unittest.TestCase):
    def _send_script(self, rhs):
        return card({"s.op": fndef(assign(["g"], [rhs]),
                                   step(call("Duel", "SendtoHand",
                                             name("g"))), params=("e", "tp"))},
                      effects=[effect({"operation": "fn/s.op"})])

    def test_legacy_confirmed_triple(self):
        row = [r for r in rows_of(self._send_script(sel(DECK)))
               if r["atom_type"] == "SEARCH"][0]["_row"]
        self.assertEqual(row["legacy_search"],
                         {"linkage": "confirmed",
                          "source_locations": ["DECK"], "via": "g"})

    def test_legacy_unresolved_non_select_group(self):
        rhs = call("Duel", "GetMatchingGroup", name("f"), name("tp"),
                   DECK, name("c"))
        row = [r for r in rows_of(self._send_script(rhs))
               if r["atom_type"] == "SEARCH"][0]["_row"]
        self.assertEqual(row["legacy_search"],
                         {"linkage": "unresolved", "source_locations": [],
                          "via": "g"})

    def test_legacy_same_region_branches_merge_confirmed(self):
        # 分支各选 DECK（orelse 覆盖）：区域同源驻留合并 → confirmed
        branch = if_step([assign(["g"], [sel(DECK)])],
                         orelse=[assign(["g"], [sel(DECK)])])
        script = card({"s.op": fndef(branch,
                                     step(call("Duel", "SendtoHand",
                                               name("g"))), params=("e",))},
                      effects=[effect({"operation": "fn/s.op"})])
        row = [r["_row"] for r in rows_of(script)
               if r["atom_type"] == "SEARCH"][0]
        self.assertEqual(row["legacy_search"]["linkage"], "confirmed")

    def test_explicit_nondeck_produces_no_search_record(self):
        recs = rows_of(self._send_script(sel(HAND)))
        self.assertEqual([r["atom_type"] for r in recs], ["SEND_TO_HAND"])


if __name__ == "__main__":
    unittest.main()
