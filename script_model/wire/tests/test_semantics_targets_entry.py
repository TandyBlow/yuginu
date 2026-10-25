# -*- coding: utf-8 -*-
"""S2 入口形参/引擎值目标：handler_param ABI 闸门与 engine_value 证明。"""
import unittest

from .semantics_fixtures import card, effect, fndef, inv, name, step
from .test_receiver_provenance import call, field
from .test_semantics_targets import one

class HandlerParamTests(unittest.TestCase):
    def test_direct_handler_param(self):
        script = card({"s.destroy": fndef(
            step(call("Duel", "Destroy", name("tc"))), params=("e", "tc"))},
            effects=[effect({"operation": "fn/s.destroy"})])
        row = one(script, "DESTROY")
        self.assertEqual(row["origin"], "handler_param")
        self.assertEqual(row["param_index"], 1)
        self.assertEqual(row["entry"], [[0, "operation", "direct", None]])

    def test_anchored_handler_param(self):
        script = card({
            "s.tg": fndef(step(call("Duel", "Destroy", name("tc"))),
                          params=("e", "tc", "tp")),
            "s.init": fndef(step(inv(name("e"), "SetOperation",
                                    field("s", "tg"))), params=("e",))},
            effects=[effect({"target": "fn/s.init"})])
        row = one(script, "DESTROY")
        self.assertEqual(row["origin"], "handler_param")
        self.assertEqual(row["entry"][0][2], "attr_registration")

    def test_helper_param_is_not_engine_abi(self):
        script = card({
            "s.op": fndef(step(call("s", "helper", name("x"))),
                          params=("e",)),
            "s.helper": fndef(step(call("Duel", "Destroy", name("cg"))),
                              params=("cg",)),
            "s.destroy": fndef(step(call("Duel", "Destroy", name("tc"))),
                               params=("e", "tc"))},
            effects=[effect({"operation": "fn/s.op"})])
        row = one(script, "DESTROY", "s.helper")
        self.assertEqual(row["origin"], "unknown")
        self.assertEqual(row["unknown_reason"], "non_handler_param")


class EngineValueTests(unittest.TestCase):
    def _anchored(self, target_expr):
        return card({
            "s.tg": fndef(step(call("Duel", "Destroy", target_expr)),
                          params=("e", "tc", "tp")),
            "s.init": fndef(step(inv(name("e"), "SetOperation",
                                     field("s", "tg"))), params=("e",))},
            effects=[effect({"target": "fn/s.init"})])

    def test_get_handler_with_provable_receiver(self):
        row = one(self._anchored({"node": "Invoke", "obj": name("e"),
                                  "method": "GetHandler", "args": []}),
                  "DESTROY")
        self.assertEqual(row["origin"], "engine_value")
        self.assertEqual(row["engine_api"], "GetHandler")
        self.assertEqual(row["receiver"], {"origin": "handler_param",
                                           "unknown_reason": None})

    def test_get_handler_receiver_unprovable(self):
        row = one(self._anchored({"node": "Invoke", "obj": name("q"),
                                  "method": "GetHandler", "args": []}),
                  "DESTROY")
        self.assertEqual(row["origin"], "unknown")
        self.assertEqual(row["unknown_reason"], "receiver_unprovable")

    def test_getlabelobject_both_forms_downgrade(self):
        for target in ({"node": "Invoke", "obj": name("e"),
                        "method": "GetLabelObject", "args": []},
                       call("Effect", "GetLabelObject", name("e"))):
            row = one(self._anchored(target), "DESTROY")
            self.assertEqual(row["origin"], "unknown")
            self.assertEqual(row["unknown_reason"], "getlabelobject_opaque")

    def test_static_engine_api_is_engine_value(self):
        row = one(self._anchored(call("Duel", "GetFirstTarget")),
                  "DESTROY")
        self.assertEqual(row["origin"], "engine_value")
        self.assertEqual(row["engine_api"], "GetFirstTarget")
