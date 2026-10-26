# -*- coding: utf-8 -*-
"""v8 核验器测试：小夹具正例与逐面篡改拒收（双份同步篡改由专门判据拒）。"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

from .v8_fixtures import ATM, COV, GDS, Env

sys_path = str(Path(__file__).resolve().parents[2] / "docs" / "wire")
if sys_path not in sys.path:
    sys.path.insert(0, sys_path)
import verify_export_v8 as main_verifier
import verify_export_v8_source as source_verifier
import verify_export_v8_summary as summary_verifier
from verify_export_v8_anchors import check_manifest, load_manifest

REPO_ROOT = Path(__file__).resolve().parents[3]


def _mutate_both(env, name, mutate):
    """双份同步篡改：art 与 repeat 同改——拒收须来自专门判据而非双跑差异。"""
    for folder in ("art", "repeat"):
        path = env.root / folder / name
        if name.endswith(".jsonl"):
            rows = [json.loads(line) for line in
                    path.read_text(encoding="utf-8").splitlines()]
            mutate(rows)
            path.write_text(
                "".join(json.dumps(r, ensure_ascii=False) + "\n"
                        for r in rows), encoding="utf-8", newline="\n")
        else:
            doc = json.loads(path.read_text(encoding="utf-8"))
            mutate(doc)
            path.write_text(json.dumps(doc, ensure_ascii=False, indent=1)
                            + "\n", encoding="utf-8")


class VerifierTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.env = Env(self.tmp.name)
        self.args = (self.env.root / "art", self.env.root / "repeat",
                     self.env.v7, self.env.acts
                     / "semantics-actions.jsonl",
                     self.env.reas / "semantics-reasons.jsonl")

    def test_positive_faces(self):
        result = main_verifier.verify_core(*self.args)
        self.assertEqual(result["rows"], 14)
        kinds, pointers = source_verifier.replay(self.env.rows(),
                                                 str(self.env.db))
        self.assertEqual(len(kinds), 14)
        self.assertGreater(pointers, 0)
        ps = summary_verifier.verify(
            self.env.root / "art", str(self.env.db),
            self.env.acts / "semantics-actions-coverage.json",
            self.env.reas / "semantics-reasons-coverage.json")
        self.assertEqual(ps["rows"], 14)

    def test_manifest_override_roundtrip_and_drift(self):
        override = Path(self.tmp.name) / "manifest.json"
        override.write_text(json.dumps(load_manifest(None)),
                            encoding="utf-8")
        self.assertEqual(check_manifest(load_manifest(str(override)),
                                        REPO_ROOT), 38)
        drifted = load_manifest(None)
        drifted[sorted(drifted)[0]] = "0" * 64
        bad = Path(self.tmp.name) / "bad.json"
        bad.write_text(json.dumps(drifted), encoding="utf-8")
        with self.assertRaises(AssertionError):
            check_manifest(load_manifest(str(bad)), REPO_ROOT)

    def _assert_reject(self, name, mutate, call):
        _mutate_both(self.env, name, mutate)
        with self.assertRaises(AssertionError):
            call()

    def test_old_field_byte_change_rejected(self):
        self._assert_reject(
            ATM, lambda rows: rows[0].update(sequence=None),
            lambda: main_verifier.verify_core(*self.args))

    def test_tail_key_swap_rejected(self):
        def swap(rows):
            row = rows[0]
            ordered = {k: row[k] for k in row
                       if k not in ("actions", "reasons")}
            ordered["reasons"] = row["reasons"]
            ordered["actions"] = row["actions"]
            rows[0] = ordered
        self._assert_reject(ATM, swap,
                            lambda: main_verifier.verify_core(*self.args))

    def test_declared_value_tamper_rejected(self):
        def flip(rows):
            for row in rows:
                if row["actions"]["applicable"]:
                    for state in row["actions"]["dimensions"].values():
                        if state["lit"] == "const":
                            state["value"] = "FORGED"
                            return
        self._assert_reject(ATM, flip,
                            lambda: source_verifier.replay(
                                self.env.rows(), str(self.env.db)))

    def test_pointer_retarget_rejected(self):
        def retarget(rows):
            for row in rows:
                if row["reasons"]["applicable"] \
                        and row["reasons"]["syntax"]["terms"]:
                    row["reasons"]["syntax"]["terms"][0]["ptr"] = \
                        row["site"] + "/args/0"
                    return
        self._assert_reject(ATM, retarget,
                            lambda: source_verifier.replay(
                                self.env.rows(), str(self.env.db)))

    def test_guards_tamper_rejected(self):
        self._assert_reject(
            GDS, lambda rows: rows[0].update(families=["FORGED"]),
            lambda: main_verifier.verify_core(*self.args))

    def test_coverage_old_key_tamper_rejected(self):
        self._assert_reject(COV, lambda doc: doc.update(rows=999999),
                            lambda: main_verifier.verify_core(*self.args))

    def test_summary_misaccount_rejected(self):
        def wrong(doc):
            doc["parameters_summary"]["rows"] += 1
        self._assert_reject(
            COV, wrong,
            lambda: summary_verifier.verify(self.env.root / "art",
                                            str(self.env.db)))


if __name__ == "__main__":
    unittest.main()
