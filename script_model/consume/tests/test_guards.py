"""扩展后的降级防护：缺输入、晚发中止、递归与清单闸门。"""
import unittest
from unittest.mock import patch

from . import fx
from script_model.consume.helpers import LibRefused, LibRegistry
from script_model.consume.runner import classify


class TestGuards(unittest.TestCase):
    def test_hash_refusal_propagates_through_entry_lookup(self):
        utility = {"source": {"sha256": "a" * 64}, "functions": {}}
        reg = LibRegistry(lambda p: utility, {"script/utility.lua": "b" * 64})
        for _ in range(2):
            with self.assertRaises(LibRefused):
                reg.entry("AddRitualProcEqual2")

    def test_claim_before_unknown_control_does_not_report_success(self):
        d = fx.script(10000051, {"s.initial_effect": fx.init_fn(
            fx.local_(["e1"], [fx.create()]),
            fx.ifstep(fx.call(fx.name("unknown")), fx.callstep(
                fx.invoke(fx.name("e1"), "SetCode", fx.lit(7)))))},
            [fx.record("e1", creation=fx.create())])
        it = fx.run(d)
        self.assertIn("e1", it.claimed)
        run = {"records": it.records, "functions": it.functions,
               "owned": {"s.initial_effect"}, "interp": it}
        self.assertEqual(classify(run, "e1")[0], "execution_pending")

    def test_supported_helper_missing_creation_is_input_gap(self):
        utility = {"source": {"sha256": "a" * 64}, "functions": {
            "Auxiliary.AddRitualProcEqual2": fx.fndef([])}}
        reg = LibRegistry(lambda p: utility if "utility" in p else None)
        creation = fx.call(fx.field(fx.name("aux"), "AddRitualProcEqual2"), fx.name("c"))
        d = fx.script(10000052, {"s.initial_effect": fx.init_fn()},
                      [fx.record("e1", creation=creation)])
        it = fx.run(d, reg)
        run = {"records": it.records, "functions": it.functions,
               "owned": {"s.initial_effect"}, "interp": it}
        self.assertEqual(classify(run, "e1")[0], "input_gap")

    def test_recursive_call_stops_with_diagnostic(self):
        d = fx.script(10000053, {
            "s.initial_effect": fx.init_fn(fx.callstep(fx.call(fx.field(fx.name("s"), "f")))),
            "s.f": fx.fndef([], fx.callstep(fx.call(fx.field(fx.name("s"), "f"))))}, [])
        self.assertEqual(fx.run(d).halted, "call_depth_exceeded")

    def test_l13_rejects_duplicates_and_changed_entry_counts(self):
        from script_model.consume.report import GateFail, run_consume
        base = {"lib_created_effect": 2, "helper_counts": {"aux.A": 1, "aux.B": 1}}
        a = {"path": "a", "node_id": "e1", "helper": "aux.A"}
        b = {"path": "b", "node_id": "e1", "helper": "aux.B"}
        for rows in ([a, a], [a, {**b, "helper": "aux.A"}]):
            with patch("script_model.consume.report.gate.check_meta", return_value=[]), \
                    patch("script_model.consume.report.runner.load_rows", return_value=rows):
                with self.assertRaisesRegex(GateFail, "L13"):
                    run_consume(None, base, "unused", "unused", full_scan=False)
