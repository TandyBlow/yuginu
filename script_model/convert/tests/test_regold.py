# -*- coding: utf-8 -*-
"""test_regold — 重出配对回归：身份键限定与验重、同签名内容配对、重序/
删除/字段丢失的冲突报告。运行：
python -m unittest discover -s script_model/convert/tests -t ."""
import unittest

from script_model.convert.regold import _CONFLICTS, _merge


class MergeTest(unittest.TestCase):
    def setUp(self):
        _CONFLICTS.clear()

    def test_insert_before_auto_authoritative(self):
        hand = {"node": "Block",
                "body": [{"node": "CallStep", "span": 6, "rt_det": True}]}
        auto = {"node": "Block",
                "body": [{"node": "CallStep", "span": 5},
                         {"node": "CallStep", "span": 6, "rt_det": True}]}
        merged = _merge(auto, hand)
        self.assertNotIn("rt_det", merged["body"][0])
        self.assertIs(merged["body"][1]["rt_det"], True)
        self.assertEqual(_CONFLICTS, [])

    def test_rt_det_auto_authoritative(self):
        """rt_det 以 auto 为权威：改表去标后 regold 不再保留手写旧标。"""
        hand = {"node": "CallStep", "span": 6, "rt_det": True}
        merged = _merge({"node": "CallStep", "span": 6}, hand)
        self.assertNotIn("rt_det", merged)

    def test_unpairable_list_reports_conflict(self):
        hand = {"node": "X", "items": [{"a": 1, "rt_det": True}]}
        auto = {"node": "X", "items": [{"a": 2}, {"a": 3}]}
        merged = _merge(auto, hand)
        self.assertNotIn("rt_det", merged["items"][0])
        self.assertTrue(any("无可配对" in c for c in _CONFLICTS))

    def test_same_sig_ambiguity_reported(self):
        hand = {"node": "Block",
                "body": [{"node": "CallStep", "span": 6, "rt_det": True}]}
        auto = {"node": "Block",
                "body": [{"node": "CallStep", "span": 6},
                         {"node": "CallStep", "span": 6}]}
        merged = _merge(auto, hand)
        self.assertNotIn("rt_det", merged["body"][0])
        self.assertNotIn("rt_det", merged["body"][1])
        self.assertTrue(any("同签名歧义" in c for c in _CONFLICTS))

    def test_same_sig_swap_paired_by_content(self):
        def mk(nid):
            return {"node": "CallStep", "span": 6,
                    "expr": {"node": "Name", "id": nid}}
        a, b = mk("a"), mk("b")
        a["rt_det"] = True   # auto 权威：标注由自动侧携带，配对按内容落位
        auto = {"node": "Block", "body": [a, b]}
        hand = {"node": "Block", "body": [mk("b"), mk("a"), ]}
        merged = _merge(auto, hand)
        self.assertIs(merged["body"][0]["rt_det"], True)
        self.assertNotIn("rt_det", merged["body"][1])
        self.assertEqual(_CONFLICTS, [])

    def test_same_sig_duplicate_ambiguous(self):
        def mk():
            return {"node": "CallStep", "span": 6,
                    "expr": {"node": "Name", "id": "x"}}
        h1, h2 = mk(), mk()
        h1["rt_det"] = True
        auto = {"node": "Block", "body": [mk(), mk()]}
        hand = {"node": "Block", "body": [h1, h2]}
        merged = _merge(auto, hand)
        self.assertNotIn("rt_det", merged["body"][0])
        self.assertNotIn("rt_det", merged["body"][1])
        self.assertTrue(any("同签名歧义" in c for c in _CONFLICTS))

    def test_spanless_reorder_reported(self):
        hand = {"node": "X",
                "branches": [{"node": "Branch", "n": 1, "rt_det": True},
                             {"node": "Branch", "n": 2}]}
        auto = {"node": "X",
                "branches": [{"node": "Branch", "n": 2},
                             {"node": "Branch", "n": 1}]}
        merged = _merge(auto, hand)
        self.assertNotIn("rt_det", merged["branches"][1])
        self.assertTrue(any("内容不一致" in c for c in _CONFLICTS))

    def test_name_collision_not_identity(self):
        fld = lambda oid: {"node": "Field", "name": "value",
                           "obj": {"node": "Name", "id": oid}}
        fa = fld("a")
        fa["rt_det"] = True   # auto 权威：同名 Field 不作身份，按内容落位
        auto = {"node": "AttrAction", "args": [fa, fld("b")]}
        hand = {"node": "AttrAction", "args": [fld("a"), fld("b")]}
        merged = _merge(auto, hand)
        self.assertIs(merged["args"][0]["rt_det"], True)
        self.assertNotIn("rt_det", merged["args"][1])
        self.assertEqual(_CONFLICTS, [])

    def test_keyed_deletion_loss_reported(self):
        hand = {"node": "CardScript",
                "effects": [{"node": "EffectRecord", "node_id": "e1",
                             "rt_det": True},
                            {"node": "EffectRecord", "node_id": "e2",
                             "unexplained": {"node": "Unexplained",
                                             "code": "x"}}]}
        auto = {"node": "CardScript",
                "effects": [{"node": "EffectRecord", "node_id": "e1",
                             "rt_det": True}]}
        merged = _merge(auto, hand)
        self.assertIs(merged["effects"][0]["rt_det"], True)
        self.assertTrue(any("e2" in c for c in _CONFLICTS))

    def test_type_mismatch_loss_reported(self):
        hand = {"node": "X",
                "field": {"node": "Y", "rt_det": True}}
        auto = {"node": "X", "field": "auto"}
        merged = _merge(auto, hand)
        self.assertEqual(merged["field"], "auto")
        self.assertTrue(any("结构类型不一致" in c for c in _CONFLICTS))

    def test_mixed_list_loss_reported(self):
        hand = {"node": "X",
                "items": ["a", {"node": "Y", "rt_det": True}]}
        auto = {"node": "X", "items": ["a", {"node": "Y"}]}
        merged = _merge(auto, hand)
        self.assertNotIn("rt_det", merged["items"][1])
        self.assertTrue(any("列表元素类型不一致" in c for c in _CONFLICTS))

    def test_dict_field_deletion_reported(self):
        hand = {"node": "EffectRecord", "node_id": "e1",
                "label_object": {"node": "RefNode", "rt_det": True}}
        auto = {"node": "EffectRecord", "node_id": "e1"}
        merged = _merge(auto, hand)
        self.assertNotIn("label_object", merged)
        self.assertTrue(any("label_object" in c for c in _CONFLICTS))
