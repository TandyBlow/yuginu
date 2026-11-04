"""Movement candidates preserve arguments without guessing subtype or source zone."""
from .movement_fixtures import MovementFixture, call, const, function, name
from .export_fixtures import _card, _step, resolve_pointer


class WireMovementTests(MovementFixture):
    def test_send_to_gy_expression_roundtrip(self):
        target = call("GetMatchingGroup", name("filter"), name("tp"))
        reason = {"node": "BinOp", "op": "+", "lhs": const("REASON_EFFECT"),
                  "rhs": const("REASON_DESTROY")}
        script = _card(80, {"s.op/~": function(_step(
            call("SendtoGrave", target, reason), span=13))},
            effects=[{"handlers": {"operation": "fn/s.op/~"}}])
        self.export(script)
        atom = self.atoms[0]
        self.assertEqual(atom["atom_type"], "SEND_TO_GY")
        self.assertEqual((atom["target"], atom["reason"]), ("<Call>", "<BinOp>"))
        self.assertIsNone(atom["quantity"])
        self.assertEqual(atom["effects"], [{"effect_index": 0, "role": "operation"}])
        self.assertIn("s.op~1~0", atom["site"])
        self.assert_arguments(script, atom)
        for absent in ("base_value", "source_locations", "is_targeting", "pos_expr"):
            self.assertNotIn(absent, atom)
        self.assertEqual(len(self.gaps), 1)  # 内层查询仍属未支持 API，不随动作消账
        self.assertEqual(self.gaps[0]["gap_kind"], "unsupported_call")
        self.assertEqual(self.gaps[0]["detail"]["method"], "GetMatchingGroup")

    def test_banish_position_and_self_subtype_are_not_inferred(self):
        positions = [const("POS_FACEUP"), const("POS_FACEDOWN"),
                     {"node": "BinOp", "op": "+", "lhs": name("position"),
                      "rhs": {"node": "Lit", "value": 0}}]
        script = _card(81, {"c81.op": function(*[
            _step(call("Remove", name("c"), pos, const("REASON_COST")), span=i)
            for i, pos in enumerate(positions, 20)])})
        self.export(script)
        self.assertEqual(len(self.atoms), 3)
        for atom, pos in zip(self.atoms, positions):
            self.assertEqual((atom["atom_type"], atom["sub_type"]), ("BANISH", ""))
            self.assertEqual(atom["reason"], "REASON_COST")
            self.assert_arguments(script, atom)
            self.assertEqual(resolve_pointer(script, atom["pos_expr"]), pos)
            self.assertNotIn("source_locations", atom)

    def test_missing_movement_parameters_never_make_dangling_pointers(self):
        for method, family, arity in (("SendtoGrave", "SEND_TO_GY", 2),
                                      ("Remove", "BANISH", 3)):
            for n in range(arity):
                with self.subTest(method=method, args=n):
                    args = [name("g"), const("POS_FACEUP"), const("REASON_EFFECT")][:n]
                    script = _card(82, {"c82.op": function(_step(call(method, *args)))})
                    self.export(script)
                    self.assertEqual(len(self.atoms), 1)
                    atom = self.atoms[0]
                    self.assert_arguments(script, atom)
                    self.assertIsNone(atom["reason"])
                    self.assertIsNone(atom["reason_expr"])
                    self.assertEqual(self.coverage["fields"][family]["reason_expr"],
                                     {"known": 0, "unknown": 1})

    def test_cost_condition_and_unreferenced_functions_remain_distinct(self):
        branch = {"node": "IfStep", "span": 11, "branches": [
            {"cond": name("eligible"), "body": {"node": "Block", "body": [
                _step(call("SendtoGrave", name("g"), const("REASON_DESTROY")))]}}]}
        script = _card(83, {
            "c83.op": function(branch),
            "c83.cost": function(_step(call("Remove", name("c"), const("POS_FACEUP"),
                                           const("REASON_COST")))),
            "c83.other": function(_step(call("SendtoGrave", name("g"), name("r")))),
        }, effects=[{"handlers": {"operation": "fn/c83.op", "cost": "fn/c83.cost"}}])
        self.export(script)
        by_function = {a["function"]: a for a in self.atoms}
        self.assertEqual(by_function["c83.op"]["atom_type"], "SEND_TO_GY")
        self.assertEqual(by_function["c83.cost"]["effects"][0]["role"], "cost")
        self.assertEqual(by_function["c83.other"]["effect_context_status"],
                         "no_direct_reference")
        for atom in self.atoms:
            self.assert_arguments(script, atom)
            self.assertEqual(self.coverage["families"][atom["atom_type"]]["status"],
                             "partial_support")

    def test_nested_same_span_calls_have_distinct_sites(self):
        inner = call("Remove", name("g"), const("POS_FACEUP"), const("REASON_EFFECT"))
        script = _card(84, {"c84.op": function(_step(call(
            "SendtoGrave", inner, const("REASON_EFFECT")), span=12))})
        self.export(script)
        self.assertEqual([a["atom_type"] for a in self.atoms], ["SEND_TO_GY", "BANISH"])
        self.assertEqual(len({a["site"] for a in self.atoms}), 2)
        for atom in self.atoms:
            self.assert_arguments(script, atom)
