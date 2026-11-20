"""Transfer coverage is per family, while missing API sites are counted once."""
import pathlib

from .export_fixtures import _card, _step
from .movement_fixtures import call, const, function, name
from .transfer_fixtures import TransferFixture, bind, literal, select


class WireTransferScopeTests(TransferFixture):
    def test_top_body_and_invoke_are_one_gap_per_api_site(self):
        methods = ("SendtoHand", "SendtoDeck")
        script = _card(97, {"c97.op": function(*[
            _step(call(method, name("g"), form="Invoke")) for method in methods])},
            top_body={"node": "Block", "body": [
                _step(call(method, name("g"))) for method in methods]})
        self.export(script)
        self.assertEqual(self.atoms, [])
        self.assertEqual(len(self.gaps), 4)
        self.assertEqual({g["gap_kind"] for g in self.gaps}, {"uncovered_wired_site"})
        for family in ("SEARCH", "SEND_TO_HAND", "SEND_TO_DECK"):
            self.assertEqual(self.coverage["families"][family]["site_accounting"],
                             {"mapped": 0, "rule_excluded": 0, "unsupported": 2})

    def test_dead_branch_excludes_both_views_but_cost_call_is_retained(self):
        hand = call("SendtoHand", name("g"), literal(None), const("REASON_COST"))
        dead = {"node": "IfStep", "span": 5, "branches": [{"cond": literal(False),
                "body": {"node": "Block", "body": [_step(hand)]}}]}
        script = _card(98, {"c98.cost": function(dead, _step(hand))},
                       effects=[{"handlers": {"cost": "fn/c98.cost"}}])
        self.export(script)
        self.assertEqual(len(self.atoms), 2)
        for family in ("SEARCH", "SEND_TO_HAND"):
            self.assertEqual(self.coverage["families"][family]["site_accounting"],
                             {"mapped": 1, "rule_excluded": 1, "unsupported": 0})
        hand = self.transfers()[0]
        self.assertEqual(hand["effects"][0]["role"], "cost")
        self.assert_transfer(script, hand)

    def test_unknown_and_nondeck_sources_never_become_confirmed_search(self):
        script = _card(99, {"c99.op": function(
            bind("field", select("LOCATION_ONFIELD")),
            _step(call("SendtoHand", name("field"), literal(None), const("REASON_EFFECT"))),
            _step(call("SendtoHand", name("unknown"), literal(None), const("REASON_EFFECT"))))})
        self.export(script)
        searches = [a for a in self.atoms if a["atom_type"] == "SEARCH"]
        self.assertEqual(len(searches), 1)
        self.assertEqual(searches[0]["linkage"], "unresolved")
        self.assertEqual([a["overlaps_with"] for a in self.transfers()], [[], ["SEARCH"]])
        self.assertEqual(self.coverage["record_accounting"]["records"], 3)
        self.assertEqual(self.coverage["record_accounting"]["unique_source_sites"], 2)

    def test_library_identity_and_unreferenced_context(self):
        script = _card(None, {"Auxiliary.transfer": function(_step(call("SendtoDeck",
            name("g"), literal(None), name("sequence"), name("r"))))})
        script["kind"] = "lib"
        script["source"]["path"] = "script/utility.lua"
        self.export(script)
        atom = self.atoms[0]
        self.assertIsNone(atom["card_id"])
        self.assertEqual(atom["source_kind"], "lib")
        self.assertEqual(atom["effect_context_status"], "no_direct_reference")
        self.assert_transfer(script, atom)

    def test_same_span_assignment_target_cannot_steal_live_call_pointer(self):
        hidden = call("SendtoDeck", name("hidden"), name("p"), name("s"), name("r"))
        target = {"node": "DynIndex", "obj": name("t"), "key": hidden}
        assignment = {"node": "Assign", "span": 5, "targets": [target],
                      "values": [literal(1)]}
        live = call("SendtoDeck", name("live"), name("p"), name("s"), name("r"))
        script = _card(101, {"c101.op": function(assignment, _step(live, span=5))})
        self.export(script)
        atom = self.atoms[0]
        self.assertEqual(atom["target"], "live")
        from .export_fixtures import resolve_pointer
        self.assertEqual(resolve_pointer(script, atom["target_expr"]), name("live"))
        self.assertIn("/targets/", self.gaps[0]["site"])
        self.assertEqual(self.gaps[0]["gap_kind"], "uncovered_wired_site")

    def test_new_views_are_deterministic_and_remain_partial(self):
        from ..export import run_export
        script = _card(100, {"c100.op": function(_step(call("SendtoHand", name("g"))),
            _step(call("SendtoDeck", name("g"), name("p"), name("s"), name("r"))))})
        self.export(script)
        other = pathlib.Path(self.tmp.name) / "repeat"
        self.assertEqual(run_export(str(self.db), str(other)), (0, None))
        for filename in ("atoms.jsonl", "gaps.jsonl", "coverage.json"):
            self.assertEqual((self.out / filename).read_bytes(), (other / filename).read_bytes())
        for family in ("SEND_TO_HAND", "SEND_TO_DECK"):
            self.assertEqual(self.coverage["families"][family]["status"], "partial_support")
        self.assertEqual(self.coverage["rates"]["semantic_completeness"], "not_yet_measurable")
