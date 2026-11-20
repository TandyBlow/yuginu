# -*- coding: utf-8 -*-
"""completeness 生产实现测试：分类契约、小库五件产物、闸门与逐卡隔离。"""
import contextlib
import io
import json
import tempfile
import unittest
from unittest.mock import patch

from ..completeness_classify import classify_call
from ..completeness_run import run_completeness
from .export_fixtures import _make_db

V8 = "daeb84794eb19d3191d24ae657e980445f76fa823cb07b2855a15c04214b39ef"


def _duel(method, *args):
    return {"node": "Invoke", "obj": {"node": "Name", "id": "Duel"},
            "method": method, "args": list(args)}


def _field(root, method, *args):
    return {"node": "Call",
            "callee": {"node": "Field", "obj": {"node": "Name",
                                                "id": root},
                       "name": method},
            "args": list(args)}


def _name(fn, *args):
    return {"node": "Call", "callee": {"node": "Name", "id": fn},
            "args": list(args)}


def _script_card(cid, body_calls):
    step = {"node": "CallStep", "span": 10, "expr": None}
    steps = []
    for call in body_calls:
        steps.append(dict(step, expr=call))
    doc = {"node": "CardScript", "format_version": "2.0", "card_id": cid,
           "source": {"path": f"script/c{cid}.lua", "sha256": "a" * 64},
           "functions": {f"c{cid}.op": {"node": "Function", "params": [],
                                        "body": {"node": "Body",
                                                 "body": steps}}},
           "effects": [], "top_body": {"node": "Body", "body": []}}
    return doc


class ClassifyContractTests(unittest.TestCase):
    def test_get_control_is_action_not_query(self):
        out = classify_call(_duel("GetControl"), "Duel", "proven_duel")
        self.assertEqual(out["primary_class"], "action_candidate")
        self.assertIn("O-ACTION", out["obligations"])

    def test_setcountlimit_unproven_keeps_identity(self):
        out = classify_call(_field("e1", "SetCountLimit"), "e1", "unproven")
        self.assertEqual(out["primary_class"], "identity_unproven")
        for obligation in ("O-IDENT", "O-DEP", "O-LIMIT", "O-DECL-ATTR"):
            self.assertIn(obligation, out["obligations"])

    def test_rdcomplete_needs_review_gap(self):
        out = classify_call(_duel("RDComplete"), "Duel", "proven_duel")
        self.assertEqual(out["primary_class"], "needs_review")
        self.assertIn("O-UNCLASSIFIED-GAP", out["obligations"])

    def test_group_clone_not_registration(self):
        out = classify_call(_field("g", "Clone"), "g", "proven_group")
        self.assertEqual(out["primary_class"], "group_operation")
        self.assertNotIn("O-REG", out["obligations"])


class RunTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        card = _script_card(1, [
            _duel("Destroy", {"node": "Name", "id": "tc"}),
            _duel("GetControl", {"node": "Name", "id": "tc"}),
            _field("e1", "SetCountLimit", {"node": "Lit", "value": 1}),
            _field("c", "RegisterEffect", {"node": "Name", "id": "e1"}),
            _name("GetID"),
            _name("s.helper", {"node": "Lit", "value": 1}),
            _field("aux", "NecroValleyFilter", {"node": "Name",
                                                "id": "tc"}),
            _duel("RDComplete"),
        ])
        card["effects"] = [{
            "node": "EffectRecord", "span": 4, "node_id": "e1",
            "origin": "create", "clone_of": None,
            "creation": {"node": "Call"},
            "register": [{"node": "RegEntry", "span": 12,
                          "via": "c:RegisterEffect",
                          "target": {"node": "Name", "id": "c"}}],
            "attrs": [{"node": "AttrAction", "span": 5,
                       "set": "SetCountLimit", "args": []}],
            "handlers": {"operation": "fn/c1.op"}, "view": None}]
        lib = {"functions": {"Auxiliary.NecroValleyFilter":
                             {"node": "Function", "params": [], "body":
                              {"node": "Body", "body": []}}}}
        self.db = str(__import__("pathlib").Path(self.tmp.name) / "v2.db")
        _make_db(self.db, [
            ("script/c1.lua", "card", "complete", "a" * 64,
             json.dumps(card)),
            ("script/utility.lua", "lib", "complete", "b" * 64,
             json.dumps(lib))])

    def _run(self, **kwargs):
        out = __import__("pathlib").Path(self.tmp.name) / "out"
        with contextlib.redirect_stdout(io.StringIO()):
            code, reason = run_completeness(self.db, str(out), **kwargs)
        return code, reason, out

    def test_pool_run_contract(self):
        code, reason, out = self._run(expect_zip=V8)
        self.assertEqual((code, reason), (0, None))
        run_row = json.loads((out / "run.json").read_text(encoding="utf-8"))
        self.assertEqual(len(run_row), 16)
        self.assertEqual(run_row["exit_code"], 0)
        self.assertEqual(run_row["counts"]["cards"], 2)
        self.assertEqual(run_row["counts"]["audit_failed"], 0)
        self.assertEqual(run_row["residue_count"], 0)
        card = [json.loads(line) for line in
                (out / "per_card.jsonl").read_text(
                    encoding="utf-8").splitlines()]
        by_path = {r["path"]: r for r in card}
        self.assertEqual(by_path["script/c1.lua"]["translation_status"],
                         "gap_listed")
        self.assertEqual(by_path["script/c1.lua"]["obligations_open"] > 0,
                         True)
        self.assertEqual(by_path["script/utility.lua"]["lib_deps"], [])
        self.assertEqual(by_path["script/c1.lua"]["lib_deps"],
                         ["script/utility.lua"])
        ledger = [json.loads(line) for line in
                  (out / "node_ledger.jsonl").read_text(
                      encoding="utf-8").splitlines()]
        keys = [(r["path"], r["ptr"]) for r in ledger]
        self.assertEqual(keys, sorted(keys))
        self.assertEqual(len(keys), len(set(keys)))
        matrix = json.loads((out / "coverage_matrix.json")
                            .read_text(encoding="utf-8"))
        self.assertEqual(matrix["residue"]["count"], 0)
        self.assertEqual(matrix["totals"]["effect_records"], 1)
        self.assertEqual(matrix["totals"]["effect_records_create"], 1)
        wired = [r for r in ledger if r["primary_class"] == "wired_action"]
        self.assertTrue(wired)
        self.assertTrue(all(
            inst["status"] == "gap"
            for r in wired for inst in r["translation"]))
        review = [r for r in ledger if r["primary_class"] == "needs_review"]
        self.assertTrue(all(
            inst["status"] == "unproven"
            and inst["gap_id"] == "G-review"
            for r in review for inst in r["translation"]
            if inst["obligation"] == "O-UNCLASSIFIED-GAP"))
        backlog = json.loads((out / "backlog.json").read_text(
            encoding="utf-8"))
        ids = {i["id"] for i in backlog["items"]}
        self.assertIn("G-action", ids)
        self.assertIn("G-review", ids)
        self.assertTrue(all(i["call_sites"] > 0 for i in
                            backlog["items"]))

    def test_gate_refusals(self):
        out = __import__("pathlib").Path(self.tmp.name) / "refused"
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(run_completeness(self.db, str(out),
                                              cards=[]),
                             (2, "empty_selection"))
            self.assertEqual(run_completeness(self.db, str(out),
                                              expect_zip="FORGED"),
                             (2, "build_zip_hash_mismatch"))
        self.assertFalse(out.exists())

    def test_audit_failed_isolated(self):
        from ..completeness_scan import scan_script
        with patch("script_model.wire.completeness_run.scan_script",
                   side_effect=RuntimeError("boom")):
            code, reason, out = self._run(expect_zip=V8)
        self.assertEqual((code, reason), (1, None))
        per_card = [json.loads(line) for line in
                    (out / "per_card.jsonl").read_text(
                        encoding="utf-8").splitlines()]
        failed = [r for r in per_card
                  if r["translation_status"] == "audit_failed"]
        self.assertEqual(len(failed), 2)
        self.assertTrue(all(r["gaps"] and r["gaps"][0]["gap_id"]
                            .startswith("G-audit-") for r in failed))


if __name__ == "__main__":
    unittest.main()
