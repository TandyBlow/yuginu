"""R1/R2: ordinary library calls and separate site/view counting units."""
import contextlib
import io
import json
import pathlib
import sqlite3
import sys
import unittest
from unittest.mock import patch
from . import test_completeness as fixtures
from .test_completeness_mutations import seal, write
from ..completeness_reconcile import reconciliation

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "docs/wire"))
from verify_completeness import verify
from verify_completeness_reconcile import reconcile


class DependencyReviewTests(unittest.TestCase):
    def setUp(self):
        self.base = fixtures.RunTests()
        self.base.setUp()
        self.addCleanup(self.base.doCleanups)
        card = fixtures._script_card(1, [fixtures._name("GetID")])
        lib = {"functions": {"GetID": {"node": "Function", "params": [],
                                      "body": {"node": "Body", "body": []}}}}
        with sqlite3.connect(self.base.db) as conn:
            conn.execute("UPDATE v2_script SET json=? WHERE kind='card'", (json.dumps(card),))
            conn.execute("UPDATE v2_script SET json=? WHERE kind='lib'", (json.dumps(lib),))

    def export(self):
        code, _, out = self.base._run()
        self.assertEqual(code, 0)
        return out

    def verify(self, out):
        with contextlib.redirect_stdout(io.StringIO()):
            return verify(out, self.base.db)

    def test_getid_candidate_is_open_and_reaches_utility(self):
        out = self.export()
        self.verify(out)
        card = json.loads((out / "per_card.jsonl").read_text(encoding="utf-8").splitlines()[0])
        self.assertEqual(card["lib_deps"], ["script/utility.lua"])
        manifest = json.loads((out / "source_manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["library_symbols"]["GetID"], ["script/utility.lua"])
        edge, = manifest["library_dependency_candidates"]["script/c1.lua"]
        self.assertEqual((edge["symbol"], edge["status"], edge["gap_id"]), ("GetID", "unproven", "G-helper"))
        rows = [json.loads(l) for l in (out / "node_ledger.jsonl").read_text(encoding="utf-8").splitlines()]
        row = next(r for r in rows if r["callee"]["method"] == "GetID")
        self.assertEqual(row["identity"]["status"], "unproven")
        self.assertIn(edge["obligation_id"], [i["id"] for i in row["translation"] if i["status"] == "gap"])

    def test_resealed_missing_mapping_is_not_an_empty_dependency(self):
        out = self.export()
        cards = [json.loads(l) for l in (out / "per_card.jsonl").read_text(encoding="utf-8").splitlines()]
        cards[0]["lib_deps"] = []
        (out / "per_card.jsonl").write_text("".join(json.dumps(r) + "\n" for r in cards), encoding="utf-8")
        manifest = json.loads((out / "source_manifest.json").read_text(encoding="utf-8"))
        manifest["library_open_dependencies"] = {}
        manifest["library_dependency_candidates"] = {}
        write(out / "source_manifest.json", manifest)
        seal(out)
        with self.assertRaisesRegex(AssertionError, "per_card fold"):
            self.verify(out)

    def test_resealed_missing_candidate_evidence_rejected(self):
        out = self.export()
        manifest = json.loads((out / "source_manifest.json").read_text(encoding="utf-8"))
        manifest["library_dependency_candidates"] = {}
        write(out / "source_manifest.json", manifest)
        seal(out)
        with self.assertRaisesRegex(AssertionError, "library source candidates"):
            self.verify(out)

    def test_duplicate_library_names_keep_all_unproven_targets(self):
        with sqlite3.connect(self.base.db) as conn:
            blob = conn.execute("SELECT json FROM v2_script WHERE kind='lib'").fetchone()[0]
            conn.execute("INSERT INTO v2_script VALUES (?,?,?,?,?)", ("script/procedure.lua", "lib", "complete", "c" * 64, blob))
        out = self.export()
        self.verify(out)
        card = json.loads((out / "per_card.jsonl").read_text(encoding="utf-8").splitlines()[0])
        self.assertEqual(card["lib_deps"], ["script/procedure.lua", "script/utility.lua"])
        manifest = json.loads((out / "source_manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["library_symbols"]["GetID"], card["lib_deps"])
        self.assertEqual(manifest["library_dependency_candidates"]["script/c1.lua"][0]["status"], "unproven")

    def test_one_sendtohand_site_has_two_view_records(self):
        root = pathlib.Path(self.base.tmp.name)
        v8 = root / "export_v8"
        v8.mkdir()
        atoms = [{"path": "script/c1.lua", "site": "/functions/op/body/body/0/expr", "atom_type": t}
                 for t in ("SEARCH", "SEND_TO_HAND")]
        (v8 / "atoms.jsonl").write_text("".join(json.dumps(a) + "\n" for a in atoms), encoding="utf-8")
        (v8 / "gaps.jsonl").write_text("", encoding="utf-8")
        matrix = {"wired": [(atoms[0]["path"], atoms[0]["site"], "SendtoHand")], "nonwired": [],
                  "record_creation": [], "decl": [], "attrs": [], "lifecycle": {}, "creation": []}
        state = dict(matrix, records=[], declarations=[])
        with patch("script_model.wire.completeness_reconcile.V8", v8), patch("verify_completeness_reconcile.HERE", root):
            for result in (reconciliation(matrix, {"script/c1.lua"}), reconcile(state, {"script/c1.lua"})):
                self.assertEqual((result["wired_tree_calls"], result["wired_v8_sites"],
                                  result["wired_v8_view_records"], result["wired_delta"]), (1, 1, 2, 0))


if __name__ == "__main__":
    unittest.main()
