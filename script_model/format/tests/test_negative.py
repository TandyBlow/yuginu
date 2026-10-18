# -*- coding: utf-8 -*-
"""test_negative — 三轮评审反例矩阵固化（spec §9）；运行：
python -m unittest discover -s script_model/format/tests"""
import copy
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import script_model.format.check as ck

SAMPLES = Path(ck.SAMPLES)


def load(stem):
    return json.loads((SAMPLES / f"{stem}.json").read_text(encoding="utf-8"))



class NegativeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = json.loads(ck.SCHEMA.read_text(encoding="utf-8"))

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        for p in SAMPLES.glob("*"):
            shutil.copy2(p, self.tmp / p.name)
        ck.SAMPLES = self.tmp

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)
        ck.SAMPLES = SAMPLES  # 恢复全局，避免同进程后续调用指向已删目录

    def put(self, raw, stem="c2139640"):
        (self.tmp / f"{stem}.json").write_text(
            json.dumps(raw, ensure_ascii=False, indent=1), encoding="utf-8")

    def check(self, stem="c2139640", expect_fail=True):
        errs = []
        ck.check_sample(self.tmp / f"{stem}.json", self.schema, errs)
        if expect_fail:
            self.assertTrue(errs, "期望 FAIL，实际通过")
            return "\n".join(errs)
        self.assertEqual(errs, [], f"期望 PASS，实际：{errs}")
        return ""

    def check_ok(self, stem="c2139640"):
        errs = []
        ck.check_sample(self.tmp / f"{stem}.json", self.schema, errs)
        self.assertEqual(errs, [], f"期望 PASS，实际：{errs}")

    def test_unexplained_nospan_rejected(self):
        raw = load("c2139640")
        cr = raw["effects"][0]["creation"]
        raw["effects"][0]["creation"] = {
            "node": "Call", "unexplained": {"node": "Unexplained", "code": "x"},
            "callee": cr["callee"], "args": cr["args"]}
        self.put(raw)
        self.assertIn("无 span 不可携带 UNEXPLAINED", self.check())

    def test_unexplained_span_zero_rejected(self):
        raw = load("c2139640")
        fd = raw["functions"]["c2139640.cost"]
        raw["functions"]["c2139640.cost"] = {
            "node": "FunctionDef", "span": 0,
            "unexplained": {"node": "Unexplained", "code": "x"},
            "params": fd["params"], "body": fd["body"]}
        raw.update(status="partial", unexplained_ids=["c2139640.cost@0"])
        self.put(raw)
        self.assertIn("无 span 不可携带 UNEXPLAINED", self.check())

    def test_unexplained_fnlit_not_missed(self):
        """FuncLit 内部节点的 unexplained 不因特例分支漏登记。"""
        raw = load("c2139640")
        ret = raw["functions"]["c2139640.cost"]["body"]["body"][0]
        ret["branches"][0]["body"]["body"][0] = {
            "node": "ReturnStep", "span": 19,
            "unexplained": {"node": "Unexplained", "code": "x"},
            "values": [{
                "node": "FuncLit", "params": [], "body": {"node": "Block",
                 "body": [{"node": "ReturnStep", "span": 19, "values": [
                     {"node": "Lit", "value": True}]}]}}]}
        self.put(raw)
        self.assertIn("UNEXPLAINED 引用键不一致", self.check())

    def test_unexplained_valid_key_passes(self):
        raw = load("c2139640")
        fd = raw["functions"]["c2139640.cost"]
        new = {"node": "FunctionDef", "span": fd["span"],
               "unexplained": {"node": "Unexplained", "code": "x"}}
        new.update({k: v for k, v in fd.items() if k not in ("node", "span")})
        raw["functions"]["c2139640.cost"] = new
        raw.update(status="partial", unexplained_ids=["c2139640.cost@18"])
        self.put(raw)
        self.check_ok()

    def test_unresolved_writer_counts(self):
        raw = load("c2139640")
        raw["shared_slots"].append({
            "node": "SharedSlot", "name": "aux.X", "scope": "aux",
            "unresolved_writer": {"node": "Unexplained", "code": "no_writer"}})
        self.put(raw)
        self.assertIn("slot/aux.X", self.check())

    def test_fake_id_rejected(self):
        raw = load("c2139640")
        fd = raw["functions"]["c2139640.cost"]
        new = {"node": "FunctionDef", "span": fd["span"],
               "unexplained": {"node": "Unexplained", "code": "x"}}
        new.update({k: v for k, v in fd.items() if k not in ("node", "span")})
        raw["functions"]["c2139640.cost"] = new
        raw.update(status="partial", unexplained_ids=["fake/key"])
        self.put(raw)
        self.assertIn("引用键不一致", self.check())

    def test_seq2_reference_passes(self):
        raw = load("c3280747")
        raw["shared_slots"].append({"node": "SharedSlot", "name": "aux.T",
                                    "writers": ["c3280747.activate@23#2"]})
        self.put(raw, "c3280747")
        self.check_ok("c3280747")

    def test_seq3_reference_rejected(self):
        raw = load("c3280747")
        raw["shared_slots"].append({"node": "SharedSlot", "name": "aux.T",
                                    "writers": ["c3280747.activate@23#3"]})
        self.put(raw, "c3280747")
        self.assertIn("序号超界", self.check("c3280747"))

    def test_declaration_line_rejected(self):
        raw = load("c2139640")
        raw["shared_slots"].append({"node": "SharedSlot", "name": "aux.T",
                                    "writers": ["c2139640.operation@25"]})
        self.put(raw)
        self.assertIn("无法解析", self.check())



if __name__ == "__main__":
    unittest.main()
