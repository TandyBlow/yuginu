# -*- coding: utf-8 -*-
"""test_structure — 结构与文件级防护反例（schema 首拦/崩溃防护/kind 一致性）。

运行：python -m unittest discover -s script_model/format/tests
"""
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


class StructureTest(unittest.TestCase):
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
        ck.SAMPLES = SAMPLES

    def put(self, raw, stem="c2139640"):
        (self.tmp / f"{stem}.json").write_text(
            json.dumps(raw, ensure_ascii=False, indent=1), encoding="utf-8")

    def check(self, stem="c2139640"):
        errs = []
        ck.check_sample(self.tmp / f"{stem}.json", self.schema, errs)
        self.assertTrue(errs, "期望 FAIL，实际通过")
        return "\n".join(errs)

    def test_handlers_list_caught_not_crash(self):
        raw = load("c2139640")
        raw["effects"][0]["handlers"] = ["condition"]
        self.put(raw)
        self.assertIn("schema", self.check())

    def test_functiondef_keyorder_caught(self):
        raw = load("c2139640")
        fd = raw["functions"]["c2139640.condition"]
        raw["functions"]["c2139640.condition"] = {
            k: fd[k] for k in ("node", "span", "role", "params", "body")}
        self.put(raw)
        self.assertIn("键序", self.check())

    def test_view_mismatch_caught(self):
        raw = load("c2139640")
        raw["effects"][0]["view"]["targets"] = "fn/c2139640.operation"
        self.put(raw)
        self.assertIn("不一致", self.check())

    def test_rt_det_required_for_indirect_call(self):
        raw = load("c49721684")
        cond = raw["functions"]["s.tdop"]["body"]["body"][1]["branches"][0]["cond"]
        cond["rhs"].pop("rt_det")
        self.put(raw, "c49721684")
        self.assertIn("必须 rt_det", self.check("c49721684"))

    def test_labelaction_oneof(self):
        raw = load("c2139640")
        raw["effects"][0]["labels"] = [{"node": "LabelAction",
                                        "target": "self"}]
        self.put(raw)
        self.assertIn("LabelAction", self.check())

    def test_kind_missing_bypass_rejected(self):
        """kind 缺失时条件必填不得绕过：kind/card_id 双删必须 FAIL。"""
        raw = load("c2139640")
        raw.pop("kind")
        raw.pop("card_id")
        self.put(raw)
        self.assertIn("schema", self.check())

    def test_function_named_node_no_crash(self):
        """函数名叫 node 的正例：键序检查不得把映射键当节点标签。"""
        raw = load("c2139640")
        raw["functions"]["node"] = copy.deepcopy(
            raw["functions"]["c2139640.condition"])
        self.put(raw)
        errs = []
        ck.check_sample(self.tmp / "c2139640.json", self.schema, errs)
        self.assertEqual(errs, [], f'函数名 node 应合法：{errs}')

    def test_dynamic_field_callee_requires_rt_det(self):
        """(g()).x() 的接收者是动态 Call——callee 是 Field 也必须 rt_det。"""
        raw = load("c2139640")
        raw["functions"]["c2139640.operation"]["body"]["body"][0] = {
            "node": "CallStep", "expr": {"node": "Call",
             "callee": {"node": "Field",
              "obj": {"node": "Call", "callee": {"node": "Name", "id": "g"},
                      "args": []},
              "name": "x"},
             "args": []}}
        self.put(raw)
        self.assertIn("必须 rt_det", self.check())

    def test_paren_static_callee_passes(self):
        """(f)(x)：Paren 只做单值调整，静态性随内层 Name——不强制 rt_det。"""
        raw = load("c2139640")
        raw["functions"]["c2139640.operation"]["body"]["body"][0] = {
            "node": "CallStep", "expr": {"node": "Call",
             "callee": {"node": "Paren",
              "expr": {"node": "Name", "id": "c2139640.operation"}},
             "args": []}}
        self.put(raw)
        errs = []
        ck.check_sample(self.tmp / "c2139640.json", self.schema, errs)
        self.assertEqual(errs, [], f"(f)(x) 应静态合法：{errs}")

    def test_card_filename_requires_card_kind(self):
        """c<id> 文件名 ⇒ kind 必须 card；lib 不允许占用卡片样例名。"""
        raw = load("c2139640")
        raw["kind"] = "lib"
        raw.pop("card_id", None)
        self.put(raw)
        p = self.tmp / "c2139640.json"
        errs = []
        ck.check_sample(p, self.schema, errs)
        from script_model.format.samples import check_files
        check_files(self.tmp, {2139640: (p, json.loads(p.read_text(
            encoding="utf-8")))}, errs)
        self.assertIn("c<id> 文件名要求 kind=card", "\n".join(errs))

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
        from script_model.format.samples import check_files
        check_files(self.tmp, {2139640: (p, json.loads(p.read_text(
            encoding="utf-8")))}, errs)
        self.assertTrue(errs and all("Error" not in e for e in errs))


if __name__ == "__main__":
    unittest.main()
