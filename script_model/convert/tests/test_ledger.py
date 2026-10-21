# -*- coding: utf-8 -*-
"""test_ledger — 完成率台账回归：门槛（build_complete/zip 哈希）拒绝、
unexplained 按 JSON code 分类（包括带 @handler 的库效果）、
分桶与 tsv 明细行。运行：python -m unittest discover -s script_model/convert/tests -t ."""
import gzip
import json
import os
import sqlite3
import tempfile
import unittest

from script_model.convert.build import set_meta
from script_model.convert.ledger import classify, write_ledger

_HASH = "a" * 64


def _fixture_db():
    conn = sqlite3.connect(":memory:")
    conn.executescript("""
    CREATE TABLE v2_script(
      path TEXT PRIMARY KEY, kind TEXT, sha256 TEXT, status TEXT,
      unexplained INTEGER, rt_det INTEGER, json TEXT, error TEXT,
      seconds REAL);
    CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT);
    """)
    rows = [
        ("script/c1.lua", "card", "complete", 0, 12,
         {"card_id": 1, "unexplained_ids": []}, None),
        ("script/c2.lua", "card", "partial", 4, 300,
         {"card_id": 2, "unexplained_ids": ["reg@5", "reg@9@activate",
                                            "reg@12@activate", "e3"]}, None),
        ("script/c3.lua", "card", "partial", 2, 0,
         {"card_id": 3, "unexplained_ids": ["e1@regop", "odd_id@x"]}, None),
        ("script/constant.lua", "lib", "complete", 0, 2,
         {"unexplained_ids": []}, None),
        ("script/c4.lua", "card", None, 0, 0, None, "ValueError: 坏了"),
    ]
    for p, k, st, nu, nr, js, err in rows:
        if js:
            js["effects"] = [
                {"node_id": uid, "unexplained": {"code":
                 "unresolved_register" if uid.startswith("reg@") else
                 "lib_created_effect" if uid != "odd_id@x" else "new_gap"}}
                for uid in js.get("unexplained_ids", [])]
            js["functions"] = {"s.initial_effect": {"role": "initial"},
                               "s.activate": {"role": "handler"},
                               "s.regop": {"role": "handler"},
                               "s.x": {"role": "handler"}}
        conn.execute("INSERT INTO v2_script VALUES(?,?,?,?,?,?,?,?,?)",
                     (p, k, "0" * 64, st, nu, nr,
                      json.dumps(js) if js else None, err, 0.1))
    set_meta(conn, "build_complete", "1")
    set_meta(conn, "build_zip_hash", _HASH)
    set_meta(conn, "wall_seconds", "1.5")
    set_meta(conn, "workers", "2")
    conn.commit()
    return conn


class LedgerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def test_gate_blocks_incomplete_build(self):
        conn = _fixture_db()
        set_meta(conn, "build_complete", "0")
        with self.assertRaises(SystemExit):
            write_ledger(conn, _HASH, self.dir)
        set_meta(conn, "build_complete", "1")
        with self.assertRaises(SystemExit):
            write_ledger(conn, "b" * 64, self.dir)   # 哈希错配
        self.assertEqual(os.listdir(self.dir), [])   # 拒绝时不落盘

    def test_classify_json_code_overrides_id_prefix(self):
        script = {"unexplained_ids": ["reg@5", "e1@regop", "missing"],
                  "effects": [
                      {"node_id": "reg@5", "unexplained": {"code": "new_gap"}},
                      {"node_id": "e1@regop", "unexplained": {
                          "code": "lib_created_effect"}}],
                  "functions": {"s.initial_effect": {"role": "initial"},
                                "s.regop": {"role": "handler"}}}
        cls, slots, other = classify("p", script)
        self.assertEqual(cls, {"new_gap": 1, "lib_created_effect": 1,
                               "missing_code": 1})
        self.assertEqual(slots, {"s.initial_effect": 2, "s.regop": 1})
        self.assertEqual(other, [("p", "missing")])

    def test_ledger_outputs(self):
        conn = _fixture_db()
        path, agg = write_ledger(conn, _HASH, self.dir)
        self.assertEqual(agg["rows"], 5)
        self.assertEqual(agg["card"]["complete"], 1)
        self.assertEqual(agg["card"]["partial"], 2)
        self.assertEqual(agg["card"]["fail"], 1)
        self.assertEqual(agg["cls"], {"unresolved_register": 3,
                                      "lib_created_effect": 2, "new_gap": 1})
        self.assertEqual(agg["slots"]["s.activate"], 2)
        self.assertEqual(agg["slots"]["s.regop"], 1)
        self.assertEqual(agg["others"], [])
        self.assertEqual(agg["ux_buckets"], {"2": 1, "3-5": 1})
        with open(path, encoding="utf-8") as f:
            md = f.read()
        self.assertIn("unresolved_register：3", md)
        self.assertIn("s.activate 2", md)
        self.assertIn("lib_created_effect：2", md)
        self.assertIn("initial_effect 体，不是顶层 chunk", md)
        tsv_path = os.path.join(self.dir, "ledger.tsv.gz")
        with gzip.open(tsv_path, "rt", encoding="utf-8") as f:
            lines = f.read().strip().split("\n")
        self.assertEqual(len(lines), 6)   # 表头 + 5 行
        header = lines[0].split("\t")
        self.assertEqual(header[:3], ["path", "kind", "card_id"])
        by_path = {ln.split("\t")[0]: ln.split("\t") for ln in lines[1:]}
        self.assertEqual(by_path["script/c2.lua"][6],
                         "reg@5;reg@9@activate;reg@12@activate;e3")
        self.assertEqual(by_path["script/c1.lua"][2], "1")
        self.assertEqual(by_path["script/constant.lua"][2], "")
        self.assertEqual(header[7:9], ["code", "error"])
        self.assertEqual(by_path["script/c2.lua"][7],
                         "unresolved_register;unresolved_register;"
                         "unresolved_register;lib_created_effect")
        self.assertEqual(by_path["script/c3.lua"][7],
                         "lib_created_effect;new_gap")
        self.assertEqual(by_path["script/c4.lua"][8], "ValueError: 坏了")


if __name__ == "__main__":
    unittest.main()
