# -*- coding: utf-8 -*-
"""v8 正例验收：字节前缀与尾键序、双跑逐字节、摘要=冻结旁路投影、v7 兼容。"""
import json
import tempfile
import unittest
from pathlib import Path

from .v8_fixtures import ATM, COV, GDS, RUN, Env

NEW_KEYS = ("actions", "reasons")
SUMMARY_KEYS = ["schema_version", "rows", "parameter_error_cards",
                "error_stages", "scope_notes", "actions", "reasons"]
ACOV = "semantics-actions-coverage.json"
RCOV = "semantics-reasons-coverage.json"
DETERMINISTIC = (ATM, "gaps.jsonl", GDS, COV)


class ExportV8Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.env = Env(cls.tmp.name)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_byte_prefix_tail_keys_and_projection(self):
        v7_lines = self.env.raw(ATM, "v7").decode("utf-8").splitlines()
        v8_lines = self.env.raw(ATM).decode("utf-8").splitlines()
        self.assertEqual(len(v7_lines), len(v8_lines))
        for v7l, v8l in zip(v7_lines, v8_lines):
            self.assertTrue(v8l.startswith(v7l[:-1] + ', "actions":'),
                            v7l[:80])
            row = json.loads(v8l)
            self.assertEqual(list(row)[-2:], list(NEW_KEYS))
            proj = {k: row[k] for k in row if k not in NEW_KEYS}
            self.assertEqual(proj, json.loads(v7l))

    def test_double_run_deterministic_files(self):
        for name in DETERMINISTIC:
            self.assertEqual(self.env.raw(name), self.env.raw(name, "repeat"),
                             name)

    def test_parameters_summary_equals_frozen_bypass_projection(self):
        cov = json.loads(self.env.raw(COV).decode("utf-8"))
        acov = json.loads((self.env.acts / ACOV).read_text(encoding="utf-8"))
        rcov = json.loads((self.env.reas / RCOV).read_text(encoding="utf-8"))
        ps = cov["parameters_summary"]
        self.assertEqual(list(ps), SUMMARY_KEYS)
        self.assertEqual(ps["rows"], 14)
        self.assertEqual((ps["parameter_error_cards"], ps["error_stages"]),
                         (0, {"actions": 0, "reasons": 0, "assembly": 0}))
        self.assertEqual(list(ps["actions"]), ["key_check", "by_family",
                                               "dimension_instances",
                                               "dimensions"])
        self.assertEqual(ps["actions"], {k: acov[k] for k in
                                         ("key_check", "by_family",
                                          "dimension_instances",
                                          "dimensions")})
        self.assertEqual(list(ps["reasons"]),
                         ["key_check", "by_family", "reasons",
                          "unique_reason_pointers", "unique_term_pointers"])
        self.assertEqual(ps["reasons"], {k: rcov[k] for k in
                                         ("key_check", "by_family", "reasons",
                                          "unique_reason_pointers",
                                          "unique_term_pointers")})
        self.assertEqual(ps["actions"]["key_check"],
                         {"records": 14, "unique_path_site_atom": 14,
                          "applicable": 4, "not_applicable": 10})
        self.assertEqual(ps["reasons"]["key_check"]["applicable"], 11)
        self.assertEqual(ps["actions"]["dimension_instances"], 6)
        dims = ps["actions"]["dimensions"]
        self.assertEqual(list(dims), sorted(dims))
        self.assertEqual(list(dims["BANISH"]), ["position"])
        self.assertEqual(list(dims["BANISH"]["position"]),
                         ["rows", "states", "const_names",
                          "non_const_nodes"])
        fam = next(iter(ps["reasons"]["reasons"]))
        self.assertEqual(list(ps["reasons"]["reasons"]),
                         list(rcov["reasons"]))
        self.assertEqual(list(ps["reasons"]["reasons"][fam]),
                         list(rcov["reasons"][fam]))

    def test_scope_notes_fixed_two_keys(self):
        cov = json.loads(self.env.raw(COV).decode("utf-8"))
        notes = cov["parameters_summary"]["scope_notes"]
        self.assertEqual(list(notes), ["actions", "reasons"])
        for text in notes.values():
            self.assertIsInstance(text, str) and self.assertTrue(text)

    def test_v7_layers_untouched(self):
        for name in ("gaps.jsonl", GDS):
            self.assertEqual(self.env.raw(name), self.env.raw(name, "v7"),
                             name)
        cov8 = json.loads(self.env.raw(COV).decode("utf-8"))
        cov7 = json.loads(self.env.raw(COV, "v7").decode("utf-8"))
        self.assertEqual(set(cov8), set(cov7) | {"parameters_summary"})
        for key, value in cov7.items():
            self.assertEqual(cov8[key], value, key)

    def test_run_contract(self):
        run = json.loads(self.env.raw(RUN).decode("utf-8"))
        run7 = json.loads(self.env.raw(RUN, "v7").decode("utf-8"))
        stable = ("rows", "atoms", "gaps", "exit_code",
                  "expect_build_zip_hash", "evidence", "cards")
        self.assertEqual({k: run[k] for k in stable},
                         {k: run7[k] for k in stable})
        self.assertEqual((run["schema"], run["sem"], run["guards"],
                          run["parameters"]), ("v8", True, run7["guards"],
                                               True))
        self.assertEqual((run["rows"], run["atoms"]), (2, 14))

    def test_applicability_crosses_in_rows(self):
        cross = {}
        for row in self.env.rows():
            key = (row["actions"]["applicable"],
                   row["reasons"]["applicable"])
            cross[key] = cross.get(key, 0) + 1
        self.assertEqual(sorted(cross), [(False, False), (False, True),
                                         (True, False), (True, True)])
        self.assertEqual(cross[(True, True)], 2)
        self.assertEqual(cross[(False, False)], 1)

    def test_same_site_search_and_base_rows_kept(self):
        rows = [r for r in self.env.rows()
                if r["atom_type"] in ("SEARCH", "SEND_TO_HAND")]
        self.assertEqual(len(rows), 2)
        self.assertEqual(len({r["site"] for r in rows}), 1)
        for row in rows:
            self.assertEqual(row["reasons"]["reason"]["lit"], "const")


if __name__ == "__main__":
    unittest.main()
