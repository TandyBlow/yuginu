"""Direct requests, Step/Complete source groups and unknown runtime cardinalities."""
from .export_fixtures import _card, _step
from .movement_fixtures import call, function, name
from .summon_fixtures import SummonFixture, summon
from .transfer_fixtures import literal


class WireSummonTests(SummonFixture):
    def test_direct_request_keeps_all_parameters_and_unknown_count(self):
        zone = {"node": "BinOp", "op": "-", "lhs": name("zones"), "rhs": literal(1)}
        script = _card(110, {"c110.op": function(_step(summon("SpecialSummon", zone=zone)))})
        self.export(script)
        record = self.atoms[0]
        self.assertEqual(record["atom_type"], "SPECIAL_SUMMON")
        self.assertEqual(record["protocol_status"], "direct_api_call")
        self.assertIsNone(record["protocol_group"])
        self.assert_summon(script, record)
        self.assertEqual(self.protocol()["mapped_api_sites"], {"direct": 1, "step": 0, "complete": 0})
        self.assertEqual(self.protocol()["source_groups"], 0)

    def test_two_steps_complete_are_one_source_group_not_three_summons(self):
        script = _card(111, {"c111.op": function(_step(summon(target=name("a"))),
            _step(summon(target=name("b"))), _step(summon("SpecialSummonComplete")))})
        self.export(script)
        self.assertEqual(len(self.atoms), 3)
        self.assertEqual(self.protocol()["source_groups"], 1)
        group = self.protocol()["groups"][0]
        self.assertEqual(len(group["step_sites"]), 2)
        self.assertEqual(len({a["protocol_group"] for a in self.atoms}), 1)
        self.assertEqual(group["complete_site"], self.atoms[2]["site"])
        self.assertFalse(group["conditional"])
        self.assertFalse(group["looped"])
        for record in self.atoms:
            self.assert_summon(script, record)
        self.assertIsNone(group["successful_summons"])

    def test_loop_step_site_does_not_become_iteration_or_card_count(self):
        loop = {"node": "ForNumStep", "var": "i", "start": literal(1), "stop": literal(3),
                "body": {"node": "Block", "body": [_step(summon())]}}
        script = _card(112, {"c112.op": function(loop, _step(summon("SpecialSummonComplete")))})
        self.export(script)
        group = self.protocol()["groups"][0]
        self.assertTrue(group["looped"])
        self.assertEqual(len(group["step_sites"]), 1)
        self.assertIsNone(group["runtime_iterations"])
        self.assertIsNone(group["successful_summons"])
        for record in self.atoms:
            self.assert_summon(script, record)

    def test_alternative_step_branches_do_not_imply_two_successes(self):
        branch = {"node": "IfStep", "branches": [{"cond": name("flag"),
            "body": {"node": "Block", "body": [_step(summon(target=name("a")))]}}],
            "orelse": {"node": "Block", "body": [_step(summon(target=name("b")))]}}
        script = _card(113, {"c113.op": function(branch, _step(summon("SpecialSummonComplete")))})
        self.export(script)
        group = self.protocol()["groups"][0]
        self.assertTrue(group["conditional"])
        self.assertEqual(len(group["step_sites"]), 2)
        self.assertIsNone(group["successful_summons"])
        self.assertEqual(self.protocol()["step_sites_in_groups"], 2)

    def test_condition_step_and_dead_branch_keep_source_accounting(self):
        dead = {"node": "IfStep", "branches": [{"cond": literal(False),
                "body": {"node": "Block", "body": [_step(summon())]}}]}
        conditional = {"node": "IfStep", "branches": [{"cond": summon(),
                       "body": {"node": "Block", "body": []}}]}
        script = _card(114, {"c114.op": function(dead, conditional,
                            _step(summon("SpecialSummonComplete")))})
        self.export(script)
        self.assertEqual(self.protocol()["source_groups"], 1)
        self.assertEqual(self.protocol()["step_sites_in_groups"], 1)
        self.assertTrue(self.protocol()["groups"][0]["conditional"])
        self.assertEqual(self.coverage["families"]["SPECIAL_SUMMON_STEP"]["site_accounting"],
                         {"mapped": 1, "rule_excluded": 1, "unsupported": 0})

    def test_repeated_completions_do_not_reuse_steps(self):
        script = _card(115, {"c115.op": function(_step(summon()),
            _step(summon("SpecialSummonComplete")), _step(summon("SpecialSummonComplete")))})
        self.export(script)
        self.assertEqual(self.protocol()["source_groups"], 1)
        self.assertEqual(self.protocol()["unresolved_complete_sites"], 1)
        self.assertIsNone(self.atoms[-1]["protocol_group"])
        self.assertEqual(self.atoms[-1]["protocol_status"], "unresolved")

    def test_missing_summon_arguments_never_make_dangling_references(self):
        for method in ("SpecialSummon", "SpecialSummonStep"):
            for count in (0, 3, 7):
                with self.subTest(method=method, count=count):
                    request = summon(method)
                    request["args"] = request["args"][:count]
                    script = _card(116, {"c116.op": function(_step(request))})
                    self.export(script)
                    self.assert_summon(script, self.atoms[0])

    def test_provable_receiver_invoke_groups_under_release(self):
        # ② 生产放行：g=Duel.GetMatchingGroup(); Step(g:GetFirst()); Complete
        # —— 可证原生接收者的 Invoke 不再阻断，组成立且计数入账
        invoke = lambda obj, method: {"node": "Invoke", "obj": obj,  # noqa: E731
                                      "method": method, "args": []}
        local_g = {"node": "LocalAssign", "targets": [name("g")],
                   "values": [call("Duel", "GetMatchingGroup")]}
        script = _card(119, {"c119.op": function(
            local_g,
            _step(summon(target=invoke(name("g"), "GetFirst"))),
            _step(summon("SpecialSummonComplete")))})
        self.export(script)
        self.assertEqual(self.protocol()["source_groups"], 1)
        self.assertEqual(len(self.protocol()["groups"][0]["step_sites"]), 1)
        self.assertTrue(all(a["protocol_group"] for a in self.atoms))
        stats = self.protocol()["invoke_receiver"]
        self.assertGreaterEqual(stats["passed_native"], 1)
        self.assertEqual(stats["blocked_unprovable"], 0)
        self.assertEqual(stats["blocked_user_value"], 0)
        self.assertGreaterEqual(self.protocol()["invoke_barriers_released"], 1)

    def test_complete_inside_loop_keeps_repetition_unknown(self):
        loop = {"node": "WhileStep", "cond": name("flag"), "body": {"node": "Block",
                "body": [_step(summon()), _step(summon("SpecialSummonComplete"))]}}
        script = _card(117, {"c117.op": function(loop)})
        self.export(script)
        group = self.protocol()["groups"][0]
        self.assertTrue(group["looped"])
        self.assertIsNone(group["runtime_iterations"])
        self.assertEqual(self.protocol()["source_groups"], 1)

    def test_complete_with_arguments_breaks_arity_contract_openly(self):
        # 契约 arity=0：带参 Complete 不落记录，site 记 unsupported 入缺口账，
        # 参数不静默丢弃；悬置 Step 以 uncovered_protocol_call 阻断留账
        script = _card(118, {"c118.op": function(
            _step(summon()), _step(call("SpecialSummonComplete", name("tp"))))})
        self.export(script)
        self.assertEqual([a["atom_type"] for a in self.atoms],
                         ["SPECIAL_SUMMON_STEP"])
        self.assertIn(("uncovered_wired_site", "SpecialSummonComplete"),
                      [(g["gap_kind"], g["detail"].get("method"))
                       for g in self.gaps])
        self.assertEqual(self.coverage["families"]["SPECIAL_SUMMON_COMPLETE"]
                         ["site_accounting"],
                         {"mapped": 0, "rule_excluded": 0, "unsupported": 1})
        self.assertEqual(self.protocol()["mapped_api_sites"]["complete"], 0)
        self.assertEqual(self.protocol()["source_groups"], 0)
        self.assertIn("uncovered_protocol_call",
                      self.atoms[0]["protocol_reason"])
