# -*- coding: utf-8 -*-
"""test_build — ③全池构建回归：数字卡/公共库精确分类、构建隔离与完成标记、
报告守卫（未完成/哈希不符拒绝）、失败入账。运行：
python -m unittest discover -s script_model/convert/tests -t ."""
import hashlib
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from script_model.convert.build import (begin_build, connect, ensure_buildable,
                                        get_meta, load_report_rows, run_build)
from script_model.convert.report import write_report

GOOD = ("local s,id=GetID()\n"
        "function c123456.initial_effect(c)\n"
        "\tlocal e1=Effect.CreateEffect(c)\n"
        "\te1:SetType(EFFECT_TYPE_IGNITION)\n"
        "\tc:RegisterEffect(e1)\n"
        "end\n")
PARTIAL = ("local s,id=GetID()\n"
           "function s.initial_effect(c)\n"
           "\tlocal e1=aux.AddRitualProcGreater2(c)\n"
           "end\n")
BROKEN = "function c11111111.initial_effect(c)\n\tlocal x=(\n"


def make_zip(path, files):
    with zipfile.ZipFile(path, "w") as zf:
        for name, text in files:
            zf.writestr(name, text)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class BuildTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.zip = self.tmp / "script.zip"
        make_zip(self.zip, [
            ("script/c123456.lua", GOOD), ("script/c234567.lua", PARTIAL),
            ("script/c11111111.lua", BROKEN),
            ("script/utility.lua", "function aux.X() end\n"),
            ("script/other.lua", "return 1\n")])
        self.db = str(self.tmp / "v2.sqlite3")
        self.conn = connect(self.db)
        self.stats = run_build(str(self.zip), self.conn, workers=1)

    def test_classification_counts(self):
        s = self.stats
        self.assertEqual((s["files"], s["card"], s["lib"]), (4, 3, 1))
        self.assertEqual(s["ok"], 3)
        self.assertEqual(s["fail"], 1)      # BROKEN 入账不静默
        self.assertEqual(s["partial"], 1)   # lib helper → partial
        self.assertEqual(s["complete"], 2)  # GOOD 卡 + 无效果库 utility
        self.assertGreater(s["rt_det"], 0)
        self.assertEqual(get_meta(self.conn, "build_complete"), "1")
        self.assertEqual(json.loads(get_meta(self.conn, "skipped_lua")),
                         ["script/other.lua"])   # 其余 .lua 不静默丢弃

    def test_rows_kind_and_error(self):
        rows = {p: (k, st, err) for p, k, st, _, _, err
                in load_report_rows(self.conn)}
        self.assertEqual(rows["script/c123456.lua"][0], "card")
        self.assertEqual(rows["script/utility.lua"][0], "lib")
        self.assertNotIn("script/other.lua", rows)          # 非卡非库不入池
        self.assertTrue(rows["script/c11111111.lua"][2])    # 错误摘要入账

    def test_isolation_rebuild_and_hash_change(self):
        n1 = len(load_report_rows(self.conn))
        run_build(str(self.zip), self.conn, workers=1)
        self.assertEqual(len(load_report_rows(self.conn)), n1)   # 同 zip 重建
        zip2 = self.tmp / "z2.zip"
        make_zip(zip2, [("script/c123456.lua", GOOD)])
        run_build(str(zip2), self.conn, workers=1)
        self.assertEqual(len(load_report_rows(self.conn)), 1)    # 集变化清库

    def test_metadata_card_id_zip_libs(self):
        row = self.conn.execute(
            "SELECT json FROM v2_script WHERE path='script/c123456.lua'"
        ).fetchone()[0]
        d = json.loads(row)
        self.assertEqual(d["card_id"], 123456)
        self.assertEqual(len(d["source"]["zip_sha256"]), 64)
        self.assertEqual([l["name"] for l in d["engine_env"]["libs"]],
                         ["utility"])   # 合成 zip 仅含此库
        self.assertTrue(all(l["sha256"] for l in d["engine_env"]["libs"]))

    def test_report_guard_and_output(self):
        zh = sha(str(self.zip))
        path, agg = write_report(self.conn, zh, str(self.tmp / "rep"))
        text = Path(path).read_text(encoding="utf-8")
        self.assertIn("数字卡", text) and self.assertIn("公共库", text)
        self.assertIn("c11111111", text)                        # 失败可追溯
        self.assertIn("未分类 lua（未入池）：1", text)           # 其余 .lua 告警
        self.assertIn("script/other.lua", text)
        self.assertEqual(agg["card"]["files"], 3)
        val = agg["validation"]
        self.assertEqual(val["bad_card_id"], [])
        self.assertEqual(val["bad_targets"], [])
        self.assertEqual(val["no_libs"], [])
        self.assertGreaterEqual(val["sampled"], 1)
        with self.assertRaises(SystemExit):                     # 未完成拒绝
            begin_build(self.conn, zh, ["x"])
            write_report(self.conn, zh, str(self.tmp / "r2"))
        self.conn.commit()
        with self.assertRaises(SystemExit):                     # 哈希不符拒绝
            write_report(self.conn, "deadbeef", str(self.tmp / "r3"))

    def test_validation_blocks_before_write(self):
        zh = sha(str(self.zip))
        row = self.conn.execute(
            "SELECT json FROM v2_script WHERE path='script/c123456.lua'"
        ).fetchone()[0]
        d = json.loads(row)
        d["card_id"] = None
        self.conn.execute(
            "UPDATE v2_script SET json=? WHERE path='script/c123456.lua'",
            (json.dumps(d),))
        self.conn.commit()
        out = self.tmp / "blocked"
        with self.assertRaises(SystemExit):
            write_report(self.conn, zh, str(out))
        self.assertFalse((out / "build.md").exists())           # 校验失败不写盘
        self.assertFalse((out / "failures.tsv.gz").exists())


if __name__ == "__main__":
    unittest.main()
