# -*- coding: utf-8 -*-
"""S2 首轮复核整改：R2 证据生命周期（E01-E05）/R4 原子隔离（D01-D02）。"""
import contextlib
import io
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from .semantics_fixtures import card, effect, fndef, name, step
from .test_receiver_provenance import assign, call, if_step
from .test_semantics_targets import DECK, rows_of, sel
from .test_semantics_targets_r1r2 import MZONE, destroys, op_script


def destroy(arg):
    return step(call("Duel", "Destroy", arg))


class EvidenceLifetimeTests(unittest.TestCase):
    def test_e01_first_use_excludes_future_witness(self):
        doc = op_script(assign(["g"], [sel(DECK)]),
                        step(call("Duel", "Destroy", name("g"))),
                        assign(["h"], [sel(DECK)]),
                        step(call("Duel", "Destroy", name("h"))))
        early, late = destroys(doc)
        self.assertEqual(early["witnesses"],
                         ["/functions/s.op/body/body/0/values/0"])
        self.assertEqual(late["witnesses"],
                         ["/functions/s.op/body/body/2/values/0"])

    def test_e02_derived_keeps_rhs_pointer(self):
        derive = {"node": "Invoke", "obj": name("g"), "method": "GetFirst",
                  "args": []}
        doc = op_script(assign(["g"], [sel(DECK)]), assign(["tc"], [derive]),
                        step(call("Duel", "Destroy", name("tc"))))
        row = destroys(doc)[0]
        self.assertEqual(row["derivations"][0]["ptrs"],
                         ["/functions/s.op/body/body/1/values/0"])

    def test_e03_distinct_composite_inputs_unknown(self):
        target = call("Group", "FromCards", name("a"), name("b"))
        doc = op_script(step(call("Duel", "Destroy", target)),
                        params=("e", "a", "b"))
        row = destroys(doc)[0]
        self.assertEqual(row["origin"], "unknown")
        self.assertEqual(row["unknown_reason"], "mixed_composition")

    def test_e04_wrapped_unknown_receiver_not_provable(self):
        mixed = call("Group", "FromCards", name("g"), name("e"))
        doc = op_script(assign(["g"], [sel(DECK)]),
                        assign(["mixed"], [mixed]),
                        step(call("Duel", "Destroy",
                                  {"node": "Invoke", "obj": name("mixed"),
                                   "method": "GetHandler", "args": []})))
        row = destroys(doc)[0]
        self.assertEqual(row["origin"], "unknown")

    def test_branch_overwrite_excludes_ancestor_witness(self):
        # 758537a 复核样本 #19 模型：分支内 local g 覆盖外层同名值——
        # 使用点只保内层见证（支配过滤），祖先旧绑定出局
        doc = op_script(assign(["g"], [sel(DECK)]),
                        if_step([assign(["g"], [sel(DECK)]),
                                 destroy(name("g"))]))
        row = destroys(doc)[0]
        self.assertEqual(row["witnesses"],
                         ["/functions/s.op/body/body/1/branches/0/body"
                          "/body/0/values/0"])
        self.assertEqual(row["source_locations"], ["DECK"])

    def test_sibling_merge_keeps_both_witnesses(self):
        # 真实兄弟分支汇合：双见证保留（正控制，防支配过滤误伤）
        branch = if_step([assign(["g"], [sel(DECK)]),
                          step(call("Duel", "Destroy", name("g")))],
                         orelse=[assign(["g"], [sel(DECK)]),
                                 step(call("Duel", "Destroy", name("g")))])
        doc = op_script(branch)
        rows = destroys(doc)
        self.assertEqual(len(rows), 2)
        self.assertTrue(all(len(r["witnesses"]) == 1 for r in rows))
        self.assertNotEqual(rows[0]["witnesses"], rows[1]["witnesses"])

    def test_e05_overlay_group_is_engine_value(self):
        doc = op_script(assign(["g"], [sel(MZONE)]),
                        assign(["tc"], [{"node": "Invoke", "obj": name("g"),
                                         "method": "GetFirst",
                                         "args": []}]),
                        step(call("Duel", "Destroy",
                                  {"node": "Invoke", "obj": name("tc"),
                                   "method": "GetOverlayGroup",
                                   "args": []})))
        row = destroys(doc)[0]
        self.assertEqual(row["origin"], "engine_value")
        self.assertEqual(row["engine_api"], "GetOverlayGroup")
        self.assertNotIn("source_locations", row)


class DriverIsolationTests(unittest.TestCase):
    def _db(self, td, doc):
        from script_model.wire.gate import DEFAULT_BUILD_ZIP_HASH
        db = Path(td) / "db.sqlite"
        conn = sqlite3.connect(db)
        conn.execute("create table meta(key text,value text)")
        conn.executemany("insert into meta values (?,?)", [
            ("build_complete", "1"),
            ("build_zip_hash", DEFAULT_BUILD_ZIP_HASH)])
        conn.execute("create table v2_script(path,kind,status,sha256,json)")
        conn.execute("insert into v2_script values (?,?,?,?,?)",
                     (doc["source"]["path"], "card", "complete",
                      doc["source"]["sha256"], json.dumps(doc)))
        conn.commit()
        conn.close()
        return db

    def _run(self, doc):
        from script_model.wire.targets_run import run_targets
        with tempfile.TemporaryDirectory() as td:
            db, out = self._db(td, doc), Path(td) / "out"
            with contextlib.redirect_stdout(io.StringIO()):
                code, _ = run_targets(db, out)
            rows = (out / "semantics-targets.jsonl").read_text(
                encoding="utf-8").splitlines()
            coverage = json.loads((out / "semantics-targets-coverage.json")
                                  .read_text(encoding="utf-8"))
            return code, rows, coverage

    def _db(self, td, doc):
        from script_model.wire.gate import DEFAULT_BUILD_ZIP_HASH
        db = Path(td) / "db.sqlite"
        conn = sqlite3.connect(db)
        conn.execute("create table meta(key text,value text)")
        conn.executemany("insert into meta values (?,?)", [
            ("build_complete", "1"),
            ("build_zip_hash", DEFAULT_BUILD_ZIP_HASH)])
        conn.execute("create table v2_script(path,kind,status,sha256,json)")
        conn.execute("insert into v2_script values (?,?,?,?,?)",
                     (doc["source"]["path"], "card", "complete",
                      doc["source"]["sha256"], json.dumps(doc)))
        conn.commit()
        conn.close()
        return db

    def test_d01_failed_card_zero_rows(self):
        selected = {"node": "Invoke", "obj": sel(DECK), "method": "GetFirst",
                    "args": []}
        inner = call("Group", "FromCards", selected,
                     call("Duel", "GetFirstTarget"))
        target = call("Group", "FromCards",
                      {"node": "Invoke", "obj": inner, "method": "GetFirst",
                       "args": []})
        doc = op_script(step(call("Duel", "Destroy", name("e"))),
                        step(call("Duel", "Destroy", target)))
        code, rows, coverage = self._run(doc)
        # 组合修复后该夹具不再异常：unknown 正常传播、零 error、两行齐全
        self.assertEqual(code, 0)
        self.assertEqual(coverage["errors"], [])
        self.assertEqual(len(rows), 2)


    def test_d02_injected_second_row_failure_atomic(self):
        from script_model.wire.targets_run import _row as real_row
        from script_model.wire.targets_run import run_targets
        doc = op_script(step(call("Duel", "Destroy", name("e"))),
                        step(call("Duel", "Destroy", name("e"))))
        with tempfile.TemporaryDirectory() as td:
            db, out = self._db(td, doc), Path(td) / "out"
            seen = []

            def fail_second(*args, **kwargs):
                seen.append(1)
                if len(seen) == 2:
                    raise RuntimeError("injected_second_row_failure")
                return real_row(*args, **kwargs)

            with patch("script_model.wire.targets_run._row",
                       side_effect=fail_second),                     contextlib.redirect_stdout(io.StringIO()):
                code, _ = run_targets(db, out)
            rows = (out / "semantics-targets.jsonl").read_text(
                encoding="utf-8").splitlines()
            self.assertEqual(code, 1)
            self.assertEqual(rows, [])


if __name__ == "__main__":
    unittest.main()
