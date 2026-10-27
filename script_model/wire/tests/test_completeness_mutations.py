"""Resealed malformed artifacts must fail semantic checks, beyond SHA checks."""
import contextlib
import copy
import hashlib
import io
import json
import pathlib
import sqlite3
import sys
import unittest

from . import test_completeness as fixtures

DOCS = pathlib.Path(__file__).resolve().parents[2] / "docs/wire"
sys.path.insert(0, str(DOCS))
from verify_completeness import verify


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False) + "\n", encoding="utf-8")


def seal(out):
    manifest = json.loads((out / "artifact_manifest.json").read_text(encoding="utf-8"))
    for n in manifest:
        manifest[n] = hashlib.sha256((out / n).read_bytes()).hexdigest()
    write(out / "artifact_manifest.json", manifest)
    run = json.loads((out / "run.json").read_text(encoding="utf-8"))
    run["node_ledger_sha256"] = manifest["node_ledger.jsonl"]
    run["matrix_sha256"] = manifest["coverage_matrix.json"]
    for ev in run["fidelity_evidence"]:
        ev["sha256"] = hashlib.sha256((out / ev["artifact"]).read_bytes()).hexdigest()
    write(out / "run.json", run)


class MutationTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.RunTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        with sqlite3.connect(self.fixture.db) as conn:
            blob = json.loads(conn.execute("SELECT json FROM v2_script WHERE kind='card'").fetchone()[0])
            steps = blob["functions"]["c1.op"]["body"]["body"]
            steps += [{"node": "CallStep", "span": 20, "expr": fixtures._duel("GetChainInfo", {}, {"node": "ConstRef", "name": "CHAININFO_TARGET_CARDS"})},
                      {"node": "ReturnStep", "span": 21, "values": [{"node": "Lit", "value": True}]}]
            conn.execute("UPDATE v2_script SET json=? WHERE kind='card'", (json.dumps(blob),))
            real = json.loads((pathlib.Path(__file__).parent / "fixtures/completeness_card.json").read_text(encoding="utf-8"))
            conn.execute("INSERT INTO v2_script VALUES (?,?,?,?,?)", (real["source"]["path"], "card", "complete", real["source"]["sha256"], json.dumps(real)))
        code, _, self.out = self.fixture._run(expect_zip=fixtures.V8)
        self.assertEqual(code, 0)
        self.db = self.fixture.db
        self.original = {p.name: p.read_bytes() for p in self.out.iterdir()}

    def _verify(self):
        with contextlib.redirect_stdout(io.StringIO()):
            return verify(self.out, self.db)

    def _restore(self):
        for n, data in self.original.items():
            (self.out / n).write_bytes(data)

    def test_positive(self):
        self.assertEqual(self._verify()["scripts"], 3)

    def test_resealed_semantic_mutations(self):
        mutations = (
            ("get_control_prefix", lambda r: r["callee"]["method"] == "GetControl", lambda r: r.update(primary_class="interaction_query")),
            ("chaininfo_context", lambda r: r["callee"]["method"] == "GetChainInfo", lambda r: r["arg_evidence"].update(info_type="FORGED")),
            ("lexical_identity", lambda r: r["callee"]["method"] == "SetCountLimit", lambda r: r["identity"].update(status="proven", object_type="Effect")),
            ("name_dynamic", lambda r: r["callee"]["method"] == "GetID", lambda r: r.update(primary_class="dynamic_call")),
            ("function_forgery", lambda r: r["primary_class"] == "wired_action" and len(r["translation"][0].get("representation", {}).get("key", [])) == 2 if r["translation"][0].get("representation") else False,
             lambda r: r["translation"][0]["representation"]["key"][0].update(function="FORGED")),
            ("lifecycle_relation", lambda r: r["node_kind"] == "EffectRecord", lambda r: r.update(source_candidates=["/FORGED"])),
            ("fidelity_closed", lambda r: r["node_kind"] == "SourceRef", lambda r: r["translation"][0].update(status="not_applicable", gap_id=None, basis="FORGED")),
        )
        for label, choose, mutate in mutations:
            with self.subTest(label=label):
                self._restore()
                rows = [json.loads(l) for l in (self.out / "node_ledger.jsonl").read_text(encoding="utf-8").splitlines()]
                row = next(r for r in rows if choose(r))
                mutate(row)
                (self.out / "node_ledger.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
                seal(self.out)
                with self.assertRaisesRegex(AssertionError, "row contract"):
                    self._verify()

    def test_resealed_missing_return_and_duplicate_view(self):
        for label in ("return", "view", "missing_view"):
            with self.subTest(label=label):
                self._restore()
                rows = [json.loads(l) for l in (self.out / "node_ledger.jsonl").read_text(encoding="utf-8").splitlines()]
                if label == "return":
                    rows = [r for r in rows if not (r["path"] == "script/c1.lua" and r["node_kind"] == "ReturnStep")]
                else:
                    row = next(r for r in rows if r["callee"]["method"] == "SendtoHand" and r["primary_class"] == "wired_action")
                    keys = row["translation"][0]["representation"]["key"]
                    if label == "missing_view":
                        keys.pop()
                    else:
                        keys[1] = copy.deepcopy(keys[0])
                (self.out / "node_ledger.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
                seal(self.out)
                with self.assertRaisesRegex(AssertionError, "node set|row contract"):
                    self._verify()

    def test_resealed_aggregate_and_status_mutations(self):
        for label in ("matrix", "lifecycle", "backlog", "closed", "library", "boolean"):
            with self.subTest(label=label):
                self._restore()
                if label in ("matrix", "lifecycle", "backlog", "boolean"):
                    name = {"matrix": "coverage_matrix.json", "lifecycle": "coverage_matrix.json", "backlog": "backlog.json", "boolean": "run.json"}[label]
                    value = json.loads((self.out / name).read_text(encoding="utf-8"))
                    if label == "matrix":
                        value["totals"]["call_nodes"] += 1
                    elif label == "lifecycle":
                        value["reconciliation"]["lifecycle_same_name"][0]["total"] = value["totals"]["effect_records"]
                    elif label == "backlog":
                        value["items"] = [r for r in value["items"] if r["id"] != "G-helper"]
                    else:
                        value["exit_code"] = False
                    write(self.out / name, value)
                else:
                    values = [json.loads(l) for l in (self.out / "per_card.jsonl").read_text(encoding="utf-8").splitlines()]
                    if label == "closed":
                        values[0]["translation_status"] = "closed"
                    else:
                        next(r for r in values if r["path"] == "script/c1.lua")["lib_deps"] = []
                    (self.out / "per_card.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in values), encoding="utf-8")
                seal(self.out)
                with self.assertRaises(AssertionError):
                    self._verify()

    def test_stale_source_detected_beyond_two_walkers(self):
        with sqlite3.connect(self.db) as conn:
            blob = json.loads(conn.execute("SELECT json FROM v2_script WHERE path='script/c1.lua'").fetchone()[0])
            blob["functions"]["c1.op"]["body"]["body"].pop()
            conn.execute("UPDATE v2_script SET json=? WHERE path='script/c1.lua'", (json.dumps(blob),))
        with self.assertRaisesRegex(AssertionError, "source manifest"):
            self._verify()


if __name__ == "__main__":
    unittest.main()
