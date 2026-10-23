"""Do not infer Step/Complete causality across calls, functions or transfer boundaries."""
from .export_fixtures import _card, _step
from .movement_fixtures import call, function, name
from .summon_fixtures import SummonFixture, summon
from .transfer_fixtures import literal


class WireSummonBoundaryTests(SummonFixture):
    def test_untraced_helper_and_opaque_invoke_break_pending_sequence(self):
        helper = {"node": "Call", "callee": {"node": "Field", "obj": name("s"),
                  "name": "helper"}, "args": []}
        opaque = {"node": "Invoke", "obj": name("obj"), "method": "custom", "args": []}
        for middle in (helper, opaque):
            with self.subTest(node=middle["node"]):
                script = _card(120, {"c120.op": function(_step(summon()), _step(middle),
                                    _step(summon("SpecialSummonComplete")))})
                self.export(script)
                self.assertEqual(self.protocol()["source_groups"], 0)
                self.assertEqual(self.protocol()["unresolved_step_sites"], 1)
                self.assertEqual(self.protocol()["unresolved_complete_sites"], 1)

    def test_return_goto_label_and_direct_summon_are_barriers(self):
        barriers = [{"node": "ReturnStep", "values": []},
                    {"node": "GotoStep", "label": "done"},
                    {"node": "LabelStep", "label": "done"}, _step(summon("SpecialSummon"))]
        for middle in barriers:
            with self.subTest(tag=middle["node"]):
                script = _card(121, {"c121.op": function(_step(summon()), middle,
                                    _step(summon("SpecialSummonComplete")))})
                self.export(script)
                self.assertEqual(self.protocol()["source_groups"], 0)
                self.assertIsNone(self.atoms[0]["protocol_group"])

    def test_different_functions_never_pair(self):
        script = _card(122, {"c122.helper": function(_step(summon())),
                            "c122.op": function(_step(summon("SpecialSummonComplete")))})
        self.export(script)
        self.assertEqual(self.protocol()["source_groups"], 0)
        self.assertEqual(self.protocol()["unresolved_step_sites"], 1)
        self.assertEqual(self.protocol()["unresolved_complete_sites"], 1)

    def test_mutually_exclusive_step_and_completion_never_pair(self):
        branch = {"node": "IfStep", "branches": [{"cond": name("flag"),
            "body": {"node": "Block", "body": [_step(summon())]}}],
            "orelse": {"node": "Block", "body": [_step(summon("SpecialSummonComplete"))]}}
        script = _card(123, {"c123.op": function(branch)})
        self.export(script)
        self.assertEqual(self.protocol()["source_groups"], 0)
        self.assertTrue(all(a["protocol_status"] == "unresolved" for a in self.atoms))

    def test_nested_completion_blocks_outer_pending_step(self):
        branch = {"node": "IfStep", "branches": [{"cond": name("flag"),
            "body": {"node": "Block", "body": [_step(summon("SpecialSummonComplete"))]}}]}
        script = _card(124, {"c124.op": function(_step(summon()), branch,
                            _step(summon("SpecialSummonComplete")))})
        self.export(script)
        self.assertEqual(self.protocol()["source_groups"], 0)
        self.assertEqual(self.protocol()["unresolved_complete_sites"], 2)

    def test_closure_step_is_not_paired_with_outer_completion(self):
        closure = {"node": "FuncLit", "params": [], "body": {"node": "Block",
                   "body": [_step(summon())]}}
        assignment = {"node": "LocalAssign", "targets": [name("f")], "values": [closure]}
        script = _card(125, {"c125.op": function(assignment,
                            _step(summon("SpecialSummonComplete")))})
        self.export(script)
        self.assertEqual(self.protocol()["source_groups"], 0)
        step = next(a for a in self.atoms if a["summon_phase"] == "step")
        self.assertIn("nested_function_scope", step["protocol_reason"])

    def test_top_body_and_invoke_sites_are_uncovered_once(self):
        methods = ("SpecialSummon", "SpecialSummonStep", "SpecialSummonComplete")
        script = _card(126, {"c126.op": function(*[
            _step(call(method, form="Invoke")) for method in methods])},
            top_body={"node": "Block", "body": [_step(call(method)) for method in methods]})
        self.export(script)
        self.assertEqual(self.atoms, [])
        self.assertEqual(len(self.gaps), 6)
        self.assertEqual(self.protocol()["source_groups"], 0)
        for family in ("SPECIAL_SUMMON", "SPECIAL_SUMMON_STEP", "SPECIAL_SUMMON_COMPLETE"):
            self.assertEqual(self.coverage["families"][family]["site_accounting"],
                             {"mapped": 0, "rule_excluded": 0, "unsupported": 2})

    def test_break_in_loop_region_is_unresolved(self):
        loop = {"node": "WhileStep", "cond": name("flag"), "body": {"node": "Block",
                "body": [_step(summon()), {"node": "BreakStep"}]}}
        script = _card(127, {"c127.op": function(loop, _step(summon("SpecialSummonComplete")))})
        self.export(script)
        self.assertEqual(self.protocol()["source_groups"], 0)
        self.assertIn("control_transfer", self.atoms[0]["protocol_reason"])

    def test_uncovered_completion_in_assignment_target_blocks_pairing(self):
        target = {"node": "DynIndex", "obj": name("t"),
                  "key": summon("SpecialSummonComplete")}
        assignment = {"node": "Assign", "targets": [target], "values": [literal(1)]}
        script = _card(128, {"c128.op": function(_step(summon()), assignment,
                            _step(summon("SpecialSummonComplete")))})
        self.export(script)
        self.assertEqual(self.protocol()["source_groups"], 0)
        self.assertEqual(self.gaps[0]["gap_kind"], "uncovered_wired_site")
        self.assertIn("uncovered_protocol_call", self.atoms[0]["protocol_reason"])

    def test_library_protocol_keeps_library_identity(self):
        script = _card(None, {"Auxiliary.summon": function(_step(summon()),
                             _step(summon("SpecialSummonComplete")))})
        script["kind"] = "lib"
        script["source"]["path"] = "script/utility.lua"
        self.export(script)
        self.assertEqual(self.protocol()["source_groups"], 1)
        for record in self.atoms:
            self.assertIsNone(record["card_id"])
            self.assertEqual(record["source_kind"], "lib")
            self.assert_summon(script, record)
