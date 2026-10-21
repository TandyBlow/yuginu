# -*- coding: utf-8 -*-
"""test_ledger — 完成率台账回归：门槛（build_complete/zip 哈希）拒绝、
unexplained 前缀分类（register 顶层/处理函数、effect_var、other 明细）、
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

    def test_classify_prefix_buckets(self):
        cls, slots, other = classify("p", ["reg@5", "reg@9@activate",
                                           "e3", "e12", "e1@regop", "x@y"])
        self.assertEqual(cls, {"register/top": 1, "register/handler": 1,
                               "effect_var": 2, "other": 2})
        self.assertEqual(slots, {"activate": 1})
        self.assertEqual(other, [("p", "e1@regop"), ("p", "x@y")])

    def test_ledger_outputs(self):
        conn = _fixture_db()
        path, agg = write_ledger(conn, _HASH, self.dir)
        self.assertEqual(agg["rows"], 5)
        self.assertEqual(agg["card"]["complete"], 1)
        self.assertEqual(agg["card"]["partial"], 2)
        self.assertEqual(agg["card"]["fail"], 1)
        self.assertEqual(agg["cls"]["register/top"], 1)
        self.assertEqual(agg["cls"]["register/handler"], 2)
        self.assertEqual(agg["slots"]["activate"], 2)
        self.assertEqual(agg["cls"]["effect_var"], 1)
        self.assertEqual(agg["others"], [("script/c3.lua", "e1@regop"),
                                         ("script/c3.lua", "odd_id@x")])
        self.assertEqual(agg["ux_buckets"], {"2": 1, "3-5": 1})
        with open(path, encoding="utf-8") as f:
            md = f.read()
        self.assertIn("register：3（顶层 1 / 处理函数 2）", md)
        self.assertIn("activate 2", md)
        self.assertIn("other：2", md)
        self.assertIn("`script/c3.lua`：`e1@regop`", md)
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
        self.assertEqual(by_path["script/c4.lua"][7], "ValueError: 坏了")


if __name__ == "__main__":
    unittest.main()
