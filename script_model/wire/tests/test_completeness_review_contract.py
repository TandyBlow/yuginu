"""R3/R4: each run's own contract and resealed object order violations."""
import contextlib
import copy
import io
import json
import pathlib
import sys
import unittest
from . import test_completeness_mutations as fixtures

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "docs/wire"))
from verify_completeness import verify


class ContractReviewTests(unittest.TestCase):
    def setUp(self):
        self.base = fixtures.MutationTests()
        self.base.setUp()
        self.addCleanup(self.base.doCleanups)
        self.out = self.base.out
        self.repeat = self.out.parent / "repeat"
        self.repeat.mkdir()
        self.restore()

    def restore(self):
        self.base._restore()
        for name, content in self.base.original.items():
            (self.repeat / name).write_bytes(content)

    def verify(self):
        with contextlib.redirect_stdout(io.StringIO()):
            return verify(self.out, self.base.db, repeat=self.repeat)

    def test_repeat_environment_values_may_differ(self):
        other = json.loads((self.repeat / "run.json").read_text(encoding="utf-8"))
        other.update(started_at="2030-01-01T00:00:00Z", wall_seconds=1.5, db="fresh.sqlite3", out="another-directory")
        fixtures.write(self.repeat / "run.json", other)
        self.assertEqual(self.verify()["scripts"], 3)

    def test_every_environment_field_in_both_runs(self):
        for folder, label in ((self.out, "primary run"), (self.repeat, "repeat run")):
            for field in ("started_at", "wall_seconds", "db", "out"):
                for case in ("missing", "null", "wrong_type"):
                    with self.subTest(copy=label, field=field, case=case):
                        self.restore()
                        run = json.loads((folder / "run.json").read_text(encoding="utf-8"))
                        if case == "missing":
                            del run[field]
                        else:
                            run[field] = None if case == "null" else (True if field == "wall_seconds" else {})
                        fixtures.write(folder / "run.json", run)
                        with self.assertRaisesRegex(AssertionError, label + ": (keys/order|string|wall_seconds)"):
                            self.verify()

    def test_evidence_array_contract_in_both_runs(self):
        for folder, label in ((self.out, "primary run"), (self.repeat, "repeat run")):
            for case in ("empty", "null", "object", "missing_entry", "duplicate_entry"):
                with self.subTest(copy=label, case=case):
                    self.restore()
                    run = json.loads((folder / "run.json").read_text(encoding="utf-8"))
                    entries = run["fidelity_evidence"]
                    run["fidelity_evidence"] = {"empty": [], "null": None, "object": {},
                                                "missing_entry": entries[:1], "duplicate_entry": entries + entries[:1]}[case]
                    fixtures.write(folder / "run.json", run)
                    with self.assertRaisesRegex(AssertionError, label + ": fidelity_evidence entries"):
                        self.verify()

    def test_each_evidence_field_and_entry_in_both_runs(self):
        for folder, label in ((self.out, "primary run"), (self.repeat, "repeat run")):
            for index in (0, 1):
                for field in ("name", "artifact", "sha256", "scope"):
                    for case in ("missing", "wrong_type"):
                        with self.subTest(copy=label, index=index, field=field, case=case):
                            self.restore()
                            run = json.loads((folder / "run.json").read_text(encoding="utf-8"))
                            entry = run["fidelity_evidence"][index]
                            if case == "missing":
                                del entry[field]
                            else:
                                entry[field] = None if field == "name" else {}
                            fixtures.write(folder / "run.json", run)
                            with self.assertRaisesRegex(AssertionError, label + f": fidelity_evidence/{index}"):
                                self.verify()

    def test_run_and_evidence_order_unknown_keys_and_scope(self):
        for folder, label in ((self.out, "primary run"), (self.repeat, "repeat run")):
            for case in ("run_order", "input_order", "count_order", "evidence_order", "extra", "scope"):
                with self.subTest(copy=label, case=case):
                    self.restore()
                    run = json.loads((folder / "run.json").read_text(encoding="utf-8"))
                    if case == "run_order":
                        run = dict(reversed(list(run.items())))
                    elif case in ("input_order", "count_order"):
                        key = "inputs" if case == "input_order" else "counts"
                        run[key] = dict(reversed(list(run[key].items())))
                    elif case == "evidence_order":
                        run["fidelity_evidence"][0] = dict(reversed(list(run["fidelity_evidence"][0].items())))
                    elif case == "extra":
                        run["fidelity_evidence"][0]["FORGED"] = True
                    else:
                        run["fidelity_evidence"][0]["scope"] = "Semantic fidelity is proved"
                    fixtures.write(folder / "run.json", run)
                    with self.assertRaisesRegex(AssertionError, label):
                        self.verify()

    def test_resealed_row_top_and_nested_orders(self):
        for case in ("top", "callee", "identity", "translation", "representation", "reference", "attrs"):
            with self.subTest(case=case):
                self.restore()
                rows = [json.loads(l) for l in (self.out / "node_ledger.jsonl").read_text(encoding="utf-8").splitlines()]
                row = next(r for r in rows if r["node_kind"] == "Call")
                parent, key = row, case
                if case == "top":
                    parent, key = rows, rows.index(row)
                elif case == "translation":
                    parent, key = row["translation"], 0
                elif case in ("representation", "reference"):
                    row = next(r for r in rows if r["translation"][0]["representation"])
                    parent, key = row["translation"][0], "representation"
                    if case == "reference":
                        parent, key = parent[key]["key"], 0
                elif case == "attrs":
                    row = next(r for r in rows if r["node_kind"] == "EffectRecord" and r["attrs"])
                    parent, key = row["attrs"], 0
                parent[key] = dict(reversed(list(parent[key].items())))
                (self.out / "node_ledger.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
                fixtures.seal(self.out)
                with self.assertRaisesRegex(AssertionError, "row contract.*field order"):
                    self.verify()


if __name__ == "__main__":
    unittest.main()
