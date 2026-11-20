"""Movement scope: explicit exclusions, unsupported forms, libraries and legacy reports."""
import json
import sqlite3
from unittest.mock import patch

from .movement_fixtures import MovementFixture, call, const, function, name
from .export_fixtures import _card, _step


class WireMovementScopeTests(MovementFixture):
    def test_top_body_and_invoke_sites_stay_uncovered(self):
        methods = ("SendtoGrave", "Remove")
        script = _card(85, {"c85.op": function(*[
            _step(call(method, name("g"), form="Invoke")) for method in methods])},
            top_body={"node": "Block", "body": [
                _step(call(method, name("g"))) for method in methods]})
        self.export(script)
        self.assertEqual(self.atoms, [])
        self.assertEqual(len(self.gaps), 4)
        self.assertEqual({g["gap_kind"] for g in self.gaps}, {"uncovered_wired_site"})
        for family in ("SEND_TO_GY", "BANISH"):
            self.assertEqual(self.coverage["families"][family]["site_accounting"],
                             {"mapped": 0, "rule_excluded": 0, "unsupported": 2})

    def test_dead_branch_is_excluded_without_hiding_live_call(self):
        target = call("SendtoGrave", name("g"), const("REASON_EFFECT"))
        dead = {"node": "IfStep", "span": 5, "branches": [
            {"cond": {"node": "Lit", "value": False},
             "body": {"node": "Block", "body": [_step(target)]}}]}
        script = _card(86, {"c86.op": function(dead, _step(target))})
        self.export(script)
        self.assertEqual(len(self.atoms), 1)
        self.assert_arguments(script, self.atoms[0])
        self.assertNotIn("/branches/", self.atoms[0]["site"])
        self.assertEqual(self.coverage["families"]["SEND_TO_GY"]["site_accounting"],
                         {"mapped": 1, "rule_excluded": 1, "unsupported": 0})

    def test_assignment_target_call_is_accounted_as_uncovered(self):
        target = {"node": "DynIndex", "obj": name("t"),
                  "key": call("Remove", name("g"))}
        script = _card(87, {"c87.op": function({"node": "Assign", "span": 5,
            "targets": [target], "values": [{"node": "Lit", "value": 1}]})})
        self.export(script)
        self.assertEqual(self.atoms, [])
        self.assertEqual(self.gaps[0]["gap_kind"], "uncovered_wired_site")
        self.assertEqual(self.coverage["families"]["BANISH"]["site_accounting"],
                         {"mapped": 0, "rule_excluded": 0, "unsupported": 1})

    def test_library_calls_keep_library_identity(self):
        script = _card(None, {"Auxiliary.op": function(_step(call(
            "SendtoGrave", name("g"), const("REASON_EFFECT"))))})
        script["kind"] = "lib"
        script["source"]["path"] = "script/utility.lua"
        self.export(script)
        atom = self.atoms[0]
        self.assertEqual(atom["source_kind"], "lib")
        self.assertIsNone(atom["card_id"])
        self.assertEqual(self.coverage["meta"]["row_counts"], {"card": 0, "lib": 1})
        self.assert_arguments(script, atom)

    def test_family_ledger_and_capability_lists_cannot_drift_apart(self):
        # coverage.families 按 family_rules 构造、site_accounting 按 capabilities
        # 分配——两份清单只改一处会让该族静默少账，这里锁死一致性
        from ..capabilities import FAMILY_METHOD
        from ..family_rules import FAMILIES
        self.assertEqual(set(FAMILIES), set(FAMILY_METHOD))
        for spec in FAMILIES.values():
            self.assertEqual(set(spec),
                             {"status", "mapper_available", "rules"})

    def test_public_family_list_and_probe_report_scope(self):
        from .. import WIRED_TYPES
        from ..report import build_report
        self.assertEqual(set(WIRED_TYPES), {"LP_RECOVER", "DESTROY", "SEARCH",
                         "DRAW", "LP_DAMAGE", "SEND_TO_GY", "BANISH",
                         "SEND_TO_HAND", "SEND_TO_DECK", "SPECIAL_SUMMON",
                         "SPECIAL_SUMMON_STEP", "SPECIAL_SUMMON_COMPLETE"})
        script = _card(88, {"c88.op": function(_step(call("SendtoGrave", name("g"))))})
        with sqlite3.connect(":memory:") as conn:
            conn.execute("CREATE TABLE v2_script(path TEXT,json TEXT)")
            conn.execute("INSERT INTO v2_script VALUES(?,?)",
                         (script["source"]["path"], json.dumps(script)))
            with patch("script_model.wire.report.text_atoms", return_value=[
                    {"type": "SEND_TO_GY"}]):
                result = build_report(conn, "", "", [88])["cards"][0]
        self.assertEqual(result["v2_records"], [])
        self.assertEqual(result["v2_only"], [])
        self.assertEqual(result["text_unwired"], ["SEND_TO_GY"])
