# -*- coding: utf-8 -*-
"""S3 守卫驱动：CLI→run_guards 输入接线负例、R4 原子隔离、双跑确定性。"""
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from script_model.wire.guards_run import run_guards

from .test_semantics_guards import COND, P, guard, ifx
from .test_receiver_provenance import call, fn, name, step

class DriverTests(unittest.TestCase):
    def _build(self, cards, target_rows, coverage):
        td = tempfile.mkdtemp()
        db = Path(td) / "v2.sqlite3"
        conn = sqlite3.connect(db)
        conn.execute("create table meta(key text, value text)")
        conn.execute("insert into meta values ('build_complete','1')")
        conn.execute("insert into meta values ('build_zip_hash','z')")
        conn.execute("create table v2_script(path text, kind text, "
                     "status text, sha256 text, json text)")
        for p, s in cards:
            conn.execute("insert into v2_script values (?,?,?,?,?)",
                         (p, "card", "ok", "a" * 64,
                          s if isinstance(s, str) else json.dumps(s)))
        conn.commit()
        conn.close()
        tp = Path(td) / "t.jsonl"
        tp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n"
                              for r in target_rows), encoding="utf-8")
        vp = Path(td) / "v.json"
        vp.write_text(json.dumps(coverage), encoding="utf-8")
        return str(db), tp, vp, Path(td)

    def test_wiring_and_isolation(self):
        script = {"source": {"path": "script/c1.lua"}, "card_id": 1,
                  "kind": "card", "functions": {"f": fn(
                      ifx((COND, [step(call("Duel", "Destroy",
                                            name("g")))])))},
                  "top_body": {}, "effects": []}
        site = P + "/0/branches/0/body/body/0/expr"
        reg = P + "/0"
        rows = [{"path": "script/c1.lua", "site": site, "atom_type":
                 "DESTROY", "witnesses": [P + "/0/branches/0/cond"],
                 "derivations": []}]
        cov = {"special_summon_protocol": {"groups": [
            {"path": "script/c1.lua", "regions": [
                {"site": reg, "flags": {"conditional": True,
                                        "looped": False}}],
             "conditional": True, "looped": False}]}}
        db, tp, vp, td = self._build(
            [("script/c1.lua", script), ("script/c2.lua", "[]")],
            rows, cov)
        out1 = td / "o1"
        code, reason = run_guards(db, str(out1), str(tp), str(vp),
                                  expect_zip="z")
        self.assertEqual(code, 1)
        self.assertEqual([e["path"] for e in
                          json.loads((out1 / "semantics-guards-coverage.json")
                                     .read_text(encoding="utf-8"))
                          ["errors"]], ["script/c2.lua"])
        got = [json.loads(l) for l in
               (out1 / "semantics-guards.jsonl")
               .read_text(encoding="utf-8").splitlines()]
        self.assertEqual([r["ptr"] for r in got],
                         [P + "/0", site, P + "/0/branches/0/cond"])
        self.assertEqual(got[0]["families"], ["protocol_region"])
        self.assertEqual(got[1]["families"], ["site"])
        self.assertEqual(got[2]["families"], ["witness"])
        self.assertEqual(got[2]["guards"], [])
        out2 = td / "o2"
        run_guards(db, str(out2), str(tp), str(vp), expect_zip="z")
        self.assertEqual((out1 / "semantics-guards.jsonl").read_bytes(),
                         (out2 / "semantics-guards.jsonl").read_bytes())

    def test_wiring_refusals(self):
        db, tp, vp, td = self._build([("script/c1.lua", {"functions": {}})],
                                     [], {})
        code, reason = run_guards(db, str(td / "o3"), str(tp),
                                  str(td / "nofile.json"), expect_zip="z")
        self.assertEqual((code, reason), (2, "frozen_input_missing"))
        code, reason = run_guards(db, str(td / "o4"), str(tp), str(vp),
                                  expect_zip="z")
        self.assertEqual(code, 2)
        self.assertTrue(str(reason).startswith("frozen_input_invalid"))


if __name__ == "__main__":
    unittest.main()
