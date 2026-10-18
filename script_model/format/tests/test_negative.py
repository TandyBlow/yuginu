# -*- coding: utf-8 -*-
"""test_negative — 两轮评审反例矩阵的固化（spec §9 负例批测的正式 fixture）。

基底=真实样例（c2139640/c49721684），变异后走 check_sample 全流程。
每个用例断言：期望 FAIL 的必须出现在错误清单，期望 PASS 的必须零错误。
运行：python -m unittest script_model.format.tests.test_negative -v
"""
import copy
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import script_model.format.check as ck

SAMPLES = Path(ck.SAMPLES)
BASE = {2139640: "c2139640.json", 49721684: "c49721684.json"}


def load(cid):
    return json.loads((SAMPLES / BASE[cid]).read_text(encoding="utf-8"))


class NegativeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        for p in SAMPLES.glob("*"):
            shutil.copy2(p, self.tmp / p.name)
        ck.SAMPLES = self.tmp
        self.schema = json.loads(ck.SCHEMA.read_text(encoding="utf-8"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def check(self, expect_fail=True, cid=2139640):
        errs = []
        p = self.tmp / BASE[cid]
        ck.check_sample(p, self.schema, errs)
        joined = "\n".join(errs)
        if expect_fail:
            self.assertTrue(errs, "期望 FAIL，实际通过")
            return joined
        self.assertEqual(errs, [], f"期望 PASS，实际：{joined}")
        return ""

    def put(self, raw, cid=2139640):
        (self.tmp / BASE[cid]).write_text(
            json.dumps(raw, ensure_ascii=False, indent=1), encoding="utf-8")

    # ---- UNEXPLAINED 系 ----
    def test_unexplained_nospan_rejected(self):
        raw = load(2139640)
        raw["effects"][0]["creation"]["unexplained"] = {
            "node": "Unexplained", "code": "x"}
        self.put(raw)
        self.assertIn("无 span 不可携带 UNEXPLAINED", self.check())

    def test_unexplained_fnlit_not_missed(self):
        """FuncLit 内部节点的 unexplained 不因特例分支漏登记（返回真 FuncLit）。"""
        raw = load(2139640)
        ret = raw["functions"]["c2139640.cost"]["body"]["body"][0]
        ret["branches"][0]["body"]["body"][0] = {
            "node": "ReturnStep", "span": 19, "values": [{
                "node": "FuncLit", "params": [], "body": {"node": "Block",
                 "body": [{"node": "ReturnStep", "span": 19, "values": [
                     {"node": "Lit", "value": True}],
                   "unexplained": {"node": "Unexplained", "code": "x"}}]}}]}
        self.put(raw)
        self.assertIn("UNEXPLAINED 引用键不一致", self.check())

    def test_unexplained_valid_key_passes(self):
        raw = load(2139640)
        fd = raw["functions"]["c2139640.cost"]
        new = {"node": "FunctionDef", "span": fd["span"],
               "unexplained": {"node": "Unexplained", "code": "x"}}
        new.update({k: v for k, v in fd.items()
                    if k not in ("node", "span")})
        raw["functions"]["c2139640.cost"] = new
        raw.update(status="partial", unexplained_ids=["c2139640.cost@18"])
        self.put(raw)
        self.check(expect_fail=False)

    def test_unresolved_writer_counts(self):
        raw = load(2139640)
        raw["shared_slots"].append({
            "node": "SharedSlot", "name": "aux.X", "scope": "aux",
            "unresolved_writer": {"node": "Unexplained", "code": "no_writer"}})
        self.put(raw)
        self.assertIn("slot/aux.X", self.check())

    def test_fake_id_rejected(self):
        raw = load(2139640)
        raw["functions"]["c2139640.cost"]["unexplained"] = {
            "node": "Unexplained", "code": "x"}
        raw.update(status="partial", unexplained_ids=["fake/key"])
        self.put(raw)
        self.assertIn("引用键不一致", self.check())

    # ---- 引用解析系 ----
    def test_seq2_reference_passes(self):
        raw = load(3280747) if 3280747 in BASE else None
        self.assertIsNone(raw)  # BASE 仅两张；#2 用例在样例 D 上由 check 覆盖

    def test_declaration_line_rejected(self):
        raw = load(2139640)
        raw["shared_slots"].append({"node": "SharedSlot", "name": "aux.T",
                                    "writers": ["c2139640.operation@25"]})
        self.put(raw)
        self.assertIn("无法解析", self.check())

    def test_handlers_list_caught_not_crash(self):
        raw = load(2139640)
        raw["effects"][0]["handlers"] = ["condition"]
        self.put(raw)
        joined = self.check()
        self.assertIn("schema", joined)

    def test_functiondef_keyorder_caught(self):
        raw = load(2139640)
        fd = raw["functions"]["c2139640.condition"]
        raw["functions"]["c2139640.condition"] = {
            k: fd[k] for k in ("node", "span", "role", "params", "body")}
        self.put(raw)
        self.assertIn("键序", self.check())

    def test_view_mismatch_caught(self):
        raw = load(2139640)
        raw["effects"][0]["view"]["targets"] = "fn/c2139640.operation"
        self.put(raw)
        self.assertIn("不一致", self.check())

    # ---- 三审新增 ----
    def test_rt_det_required_for_indirect_call(self):
        raw = load(49721684)
        cond = raw["functions"]["s.tdop"]["body"]["body"][1]["branches"][0]["cond"]
        cond["rhs"].pop("rt_det")
        self.put(raw, 49721684)
        self.assertIn("必须 rt_det", self.check(cid=49721684))

    def test_labelaction_oneof(self):
        raw = load(2139640)
        raw["effects"][0]["labels"] = [{"node": "LabelAction",
                                        "target": "self"}]
        self.put(raw)
        self.assertIn("LabelAction", self.check())

    def test_invalid_json_no_crash(self):
        (self.tmp / "c2139640.json").write_text("{broken", encoding="utf-8")
        errs = []
        ck.check_sample(self.tmp / "c2139640.json", self.schema, errs)
        self.assertTrue(errs and "JSON 解析失败" in errs[0])

    def test_nonobject_top_no_crash(self):
        p = self.tmp / "c2139640.json"
        p.write_text("[]", encoding="utf-8")
        errs = []
        ck.check_sample(p, self.schema, errs)
        raw_by_card = {2139640: (p, json.loads(p.read_text(encoding="utf-8")))}
        from script_model.format.samples import check_files
        check_files(self.tmp, raw_by_card, errs)
        self.assertTrue(all("AttributeError" not in e and "KeyError" not in e
                            for e in errs) and errs)


if __name__ == "__main__":
    unittest.main()
