"""Basic hand/deck transfers retain expressions without inventing return subtypes."""
from .export_fixtures import _card, _step, resolve_pointer
from .movement_fixtures import call, const, function, name
from .transfer_fixtures import TransferFixture, bind, literal, select


class WireTransferTests(TransferFixture):
    def test_hand_raw_parameters_and_unknown_search_coexist(self):
        script = _card(91, {"s.op/~": function(_step(call(
            "SendtoHand", name("g"), literal(None), const("REASON_EFFECT"))))})
        self.export(script)
        self.assertEqual([a["atom_type"] for a in self.atoms], ["SEARCH", "SEND_TO_HAND"])
        search, hand = self.atoms
        self.assertEqual(search["linkage"], "unresolved")
        self.assertEqual(search["site"], hand["site"])
        self.assertEqual(hand["recipient"], "None")  # 原始 nil 实参，不默认玩家
        self.assertEqual(hand["overlaps_with"], ["SEARCH"])
        self.assert_transfer(script, hand)
        self.assertEqual(self.coverage["record_accounting"]["unique_source_sites"], 1)
        self.assertEqual(self.coverage["record_accounting"]["shared_source_sites"], 1)

    def test_same_span_nondeck_then_deck_preserves_specialization_site(self):
        script = _card(92, {"c92.op": function(
            bind("gy", select("LOCATION_GRAVE")), bind("deck", select("LOCATION_DECK")),
            _step(call("SendtoHand", name("gy"), literal(None), const("REASON_EFFECT"))),
            _step(call("SendtoHand", name("deck"), literal(None), const("REASON_EFFECT"))))})
        self.export(script)
        self.assertEqual([a["atom_type"] for a in self.atoms],
                         ["SEND_TO_HAND", "SEARCH", "SEND_TO_HAND"])
        first, search, second = self.atoms
        self.assertNotEqual(first["site"], search["site"])
        self.assertEqual(second["site"], search["site"])
        self.assertEqual(search["linkage"], "confirmed")
        self.assertEqual(first["overlaps_with"], [])
        self.assertEqual(second["overlaps_with"], ["SEARCH"])
        for atom in (first, second):
            self.assert_transfer(script, atom)
        families = self.coverage["families"]
        self.assertEqual(families["SEARCH"]["site_accounting"],
                         {"mapped": 1, "rule_excluded": 1, "unsupported": 0})
        self.assertEqual(families["SEND_TO_HAND"]["site_accounting"],
                         {"mapped": 2, "rule_excluded": 0, "unsupported": 0})

    def test_deck_sequence_and_dynamic_reason_are_preserved(self):
        reason = {"node": "BinOp", "op": "+", "lhs": const("REASON_COST"),
                  "rhs": name("reason_flag")}
        sequences = [const("SEQ_DECKSHUFFLE"), const("SEQ_DECKBOTTOM"), name("sequence")]
        script = _card(93, {"c93.op": function(*[
            _step(call("SendtoDeck", name("c"), literal(None), sequence, reason))
            for sequence in sequences])})
        self.export(script)
        self.assertEqual(len(self.atoms), 3)
        for atom, sequence in zip(self.atoms, sequences):
            self.assertEqual(atom["atom_type"], "SEND_TO_DECK")
            self.assertEqual(atom["reason"], "<BinOp>")
            self.assert_transfer(script, atom)
            self.assertEqual(resolve_pointer(script, atom["sequence_expr"]), sequence)
            self.assertEqual(resolve_pointer(script, atom["reason_expr"]), reason)

    def test_missing_transfer_parameters_keep_schema_without_dangling_refs(self):
        for method, family, arity in (("SendtoHand", "SEND_TO_HAND", 3),
                                      ("SendtoDeck", "SEND_TO_DECK", 4)):
            for count in range(arity):
                with self.subTest(method=method, args=count):
                    args = [name("g"), literal(None), name("x"), name("r")][:count]
                    script = _card(94, {"c94.op": function(_step(call(method, *args)))})
                    self.export(script)
                    atom = self.transfers()[0]
                    self.assertIsNone(atom["reason"])
                    self.assertIsNone(atom["reason_expr"])
                    self.assert_transfer(script, atom)
                    self.assertEqual(self.coverage["fields"][family]["reason_expr"],
                                     {"known": 0, "unknown": 1})

    def test_extra_arguments_remain_reachable_in_source_call(self):
        args = [name("g"), name("player"), name("seq"), const("REASON_EFFECT"),
                name("extra_a"), name("extra_b")]
        script = _card(95, {"c95.op": function(_step(call("SendtoDeck", *args)))})
        self.export(script)
        atom = self.atoms[0]
        self.assert_transfer(script, atom)
        self.assertEqual(resolve_pointer(script, atom["site"])["args"], args)

    def test_nested_same_api_calls_keep_separate_sites_and_overlaps(self):
        inner = call("SendtoHand", name("inner"), name("p"), name("r"))
        script = _card(96, {"c96.op": function(_step(call("SendtoHand", inner,
                                                      name("p"), name("r"))))})
        self.export(script)
        self.assertEqual(len(self.atoms), 4)
        hands = self.transfers()
        self.assertNotEqual(hands[0]["site"], hands[1]["site"])
        for atom in hands:
            self.assert_transfer(script, atom)
            self.assertEqual(atom["overlaps_with"], ["SEARCH"])
        self.assertEqual(self.coverage["record_accounting"]["shared_source_sites"], 2)
