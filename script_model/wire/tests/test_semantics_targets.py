# -*- coding: utf-8 -*-
"""S2 目标来源：origin 六类正例/负例、派生链、组合、引擎值、缺参与不适用。"""
import unittest

from .semantics_fixtures import card, effect, fndef, inv, name, step
from .test_receiver_provenance import assign, call, field, if_step

from script_model.wire.attribution import build_context
from script_model.wire.legacy_search import LegacySearch
from script_model.wire.semantics import _records
from script_model.wire.summon_structure import nodes
from script_model.wire.targets import Engine
from script_model.wire.targets_gates import Gates
from script_model.wire.targets_run import _row, scan_function
from script_model.wire.walk import escape

LIT0 = {"node": "Lit", "value": 0}
LIT1 = {"node": "Lit", "value": 1}
DECK = {"node": "ConstRef", "name": "LOCATION_DECK"}


def sel(region):
    return call("Duel", "SelectMatchingCard", name("f"), name("tp"),
                name("ct"), region, LIT0, LIT1)


def rows_of(script):
    ctx = build_context(script)
    id2ptr = {id(n): p for p, n in nodes(script, "")}
    engines, legacy = {}, LegacySearch()
    for fn, fndef in (script.get("functions") or {}).items():
        engine = Engine(fn, list(fndef.get("params") or []),
                        ctx["entries_of"], id2ptr,
                        Gates(fndef.get("body"),
                              f"/functions/{escape(fn)}/body"))
        scan_function(engine, legacy, script, fn)
        engines[fn] = engine
    return [dict(r, **{"_row": _row(script, r, engines, legacy)})
            for r in _records(script)]


def one(script, atom, fn=None):
    hits = [x["_row"] for x in rows_of(script) if x["atom_type"] == atom
            and (fn is None or x["function"] == fn)]
    assert hits, atom
    return hits[0]


def select_card(atom="DESTROY", region=None, tail=None):
    region = region or {"node": "ConstRef", "name": "LOCATION_DECK"}
    body = [assign(["g"], [sel(region)]),
            tail or step(call("Duel", "Destroy", name("g")))]
    return card({"s.op": fndef(*body, params=("e", "tp"))},
                effects=[effect({"operation": "fn/s.op"})])


class SelectOriginTests(unittest.TestCase):
    def test_direct_select_with_declared_region(self):
        row = one(select_card(), "DESTROY")
        self.assertEqual(row["origin"], "select")
        self.assertEqual(row["source_locations"], ["DECK"])
        self.assertEqual(len(row["witnesses"]), 1)
        self.assertTrue(row["witnesses"][0].endswith("/values/0"))

    def test_alias_keeps_select_origin_with_derivation(self):
        script = card({"s.op": fndef(
            assign(["g"], [sel(None or {"node": "ConstRef",
                                        "name": "LOCATION_DECK"})]),
            assign(["sg"], [name("g")]),
            step(call("Duel", "SendtoGrave", name("sg"))), params=("e", "tp"))},
            effects=[effect({"operation": "fn/s.op"})])
        row = one(script, "SEND_TO_GY")
        self.assertEqual(row["origin"], "select")
        self.assertEqual(row["source_locations"], ["DECK"])
        self.assertEqual(row["derivations"],
                         [{"op": "alias", "name": "g", "ptrs":
                           [row["derivations"][0]["ptrs"][0]]}])

    def test_derived_group_preserves_origin(self):
        first = {"node": "Invoke", "obj": name("g"), "method": "GetFirst",
                 "args": []}
        script = card({"s.op": fndef(
            assign(["g"], [sel({"node": "ConstRef",
                                "name": "LOCATION_DECK"})]),
            assign(["tc"], [first]),
            step(call("Duel", "Destroy", name("tc"))), params=("e", "tp"))},
            effects=[effect({"operation": "fn/s.op"})])
        row = one(script, "DESTROY")
        self.assertEqual(row["origin"], "select")
        self.assertEqual(row["source_locations"], ["DECK"])
        self.assertEqual([d["op"] for d in row["derivations"]],
                         ["GetFirst"])

    def test_same_region_branches_accumulate_witnesses(self):
        branch = if_step([assign(["g"], [sel({"node": "ConstRef",
                                              "name": "LOCATION_DECK"})])],
                         orelse=[assign(["g"], [sel({"node": "ConstRef",
                                                     "name": "LOCATION_DECK"})
                                                ])])
        script = card({"s.op": fndef(branch,
                                     step(call("Duel", "Destroy",
                                               name("g"))), params=("e",))},
                      effects=[effect({"operation": "fn/s.op"})])
        row = one(script, "DESTROY")
        self.assertEqual(row["origin"], "select")
        self.assertEqual(len(row["witnesses"]), 2)  # 双见证不声称唯一起点

    def test_undeclared_region_select_keeps_empty_locations(self):
        row = one(select_card(region=name("loc")), "DESTROY")
        self.assertEqual(row["origin"], "select")
        self.assertEqual(row["source_locations"], [])


class CompositeAndBoundaryTests(unittest.TestCase):
    def test_from_cards_uniform_inputs_keep_select(self):
        fc = call("Group", "FromCards", name("a"), name("b"))
        script = card({"s.op": fndef(
            assign(["a"], [sel({"node": "ConstRef", "name": "LOCATION_DECK"})]),
            assign(["b"], [sel({"node": "ConstRef", "name": "LOCATION_DECK"})]),
            assign(["g"], [fc]),
            step(call("Duel", "Destroy", name("g"))), params=("e", "tp"))},
            effects=[effect({"operation": "fn/s.op"})])
        row = one(script, "DESTROY")
        self.assertEqual(row["origin"], "select")
        self.assertEqual([d["op"] for d in row["derivations"]],
                         ["Group.FromCards"])

    def test_from_cards_mixed_inputs_unknown(self):
        fc = call("Group", "FromCards", name("a"), name("tc"))
        script = card({
            "s.op": fndef(
                assign(["a"], [sel({"node": "ConstRef",
                                    "name": "LOCATION_DECK"})]),
                assign(["g"], [fc]),
                step(call("Duel", "Destroy", name("g"))), params=("e", "tp")),
            "s.destroy": fndef(step(call("Duel", "Destroy", name("tc"))),
                               params=("e", "tc"))},
            effects=[effect({"operation": "fn/s.op"}),
                     effect({"operation": "fn/s.destroy"})])
        row = one(script, "DESTROY", "s.op")
        self.assertEqual(row["origin"], "unknown")
        self.assertEqual(row["unknown_reason"], "mixed_composition")

    def test_expanded_rule_table_faces(self):
        # 池内高频合法 API 的声明面：组上选择=派生；静态引擎值；带接收者引擎值
        select = {"node": "Invoke", "obj": name("g"), "method": "Select",
                  "args": [name("tp"), LIT0, LIT1]}
        battle = {"node": "Invoke", "obj": name("tc"),
                  "method": "GetBattleTarget", "args": []}
        script = card({
            "s.op": fndef(assign(["g"], [sel({"node": "ConstRef",
                                              "name": "LOCATION_DECK"})]),
                          assign(["sg"], [select]),
                          step(call("Duel", "Destroy", name("sg"))),
                          params=("e", "tp")),
            "s.destroy": fndef(step(call("Duel", "Destroy", battle)),
                               params=("e", "tc"))},
            effects=[effect({"operation": "fn/s.op"}),
                     effect({"operation": "fn/s.destroy"})])
        self.assertEqual(one(script, "DESTROY", "s.op")["origin"], "select")
        self.assertEqual([d["op"] for d in
                          one(script, "DESTROY", "s.op")["derivations"]],
                         ["Select"])
        row = one(script, "DESTROY", "s.destroy")
        self.assertEqual(row["origin"], "engine_value")
        self.assertEqual(row["engine_api"], "GetBattleTarget")
        self.assertEqual(row["receiver"]["origin"], "handler_param")

    def test_missing_argument_and_not_applicable(self):
        script = card({"s.op": fndef(step(call("Duel", "Destroy")),
                                     step(call("Duel", "Draw", name("tp"),
                                               LIT1)),
                                     params=("e", "tp"))},
                      effects=[effect({"operation": "fn/s.op"})])
        self.assertEqual(one(script, "DESTROY")["unknown_reason"],
                         "missing_argument")
        draw = one(script, "DRAW")
        self.assertFalse(draw["applicable"])
        self.assertEqual(draw["unknown_reason"], "not_applicable")


if __name__ == "__main__":
    unittest.main()
