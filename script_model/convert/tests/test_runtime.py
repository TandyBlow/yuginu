# -*- coding: utf-8 -*-
"""test_runtime — rt_det 生成回归（裁决二口径 A）：方法类别表、消费位/
丢弃位、间接调用、GetID 派生引用、以及"转换器 rt_det ⊇ 样例手写 rt_det"
覆盖不变式（22 点初始正例 + regold 后并集）。运行：
python -m unittest discover -s script_model/convert/tests -t ."""
import json
import zipfile
from collections import Counter
from pathlib import Path
import unittest

from script_model.convert.align import SAMPLES, ZIP, convert_sample, sha256_of
from script_model.convert.runtime import classify_method, mark
from script_model.convert.tests.test_convert import conv, script

RUNTIME_METHODS = ("SelectMatchingCard", "GetMatchingGroup", "GetCount",
                   "GetLabelObject", "GetCurrentPhase", "CheckPhaseActivity",
                   "GetFieldGroupCount", "GetLocationCount", "SelectTarget",
                   "GetFirst", "GetLabel", "GetID", "TossDice", "AnnounceRace",
                   "AnnounceNumber", "GetFirstTarget", "GetRitualMaterial",
                   "SelectSubGroup")


class ClassifyTest(unittest.TestCase):
    def test_runtime_methods(self):
        for m in RUNTIME_METHODS:
            self.assertEqual(classify_method(m), "runtime", m)

    def test_action_and_pure(self):
        self.assertEqual(classify_method("Destroy"), "action")
        self.assertEqual(classify_method("SpecialSummonStep"), "action")
        self.assertEqual(classify_method("Draw"), "action")
        self.assertEqual(classify_method("Hint"), "pure")
        self.assertEqual(classify_method("SetType"), "pure")
        self.assertEqual(classify_method("RegisterEffect"), "pure")


class MarkTest(unittest.TestCase):
    def test_read_marked_even_bare(self):
        cs = conv(script(
            "\tDuel.TossDice(tp,1)\n"
            "\tDuel.Hint(HINT_SELECTMSG,tp,HINTMSG_CONFIRM)\n"))
        toss, hint = cs.functions["c123456.initial_effect"].body.body
        self.assertIs(toss.expr.rt_det, True)
        self.assertIs(hint.expr.rt_det, False)

    def test_action_consumed_marked_discarded_not(self):
        cs = conv(script(
            "\tif Duel.Destroy(tc,0)~=0 then\n"
            "\t\tDuel.Destroy(tc,0)\n"
            "\tend\n"))
        br = cs.functions["c123456.initial_effect"].body.body[0].branches[0]
        self.assertIs(br.cond.lhs.rt_det, True)
        self.assertIs(br.body.body[0].expr.rt_det, False)

    def test_indirect_callee_marked(self):
        cs = conv(script(
            "\tlocal x=aux.NecroValleyFilter()(c)\n"))
        call = cs.functions["c123456.initial_effect"].body.body[0].values[0]
        self.assertIs(call.rt_det, True)

    def test_getid_derived_names_marked(self):
        cs = conv(
            "local s,id,o=GetID()\n"
            "function c123456.initial_effect(c)\n"
            "\tlocal e1=Effect.CreateEffect(c)\n"
            "\te1:SetProperty(EFFECT_FLAG_CARD_TARGET, id)\n"
            "\tif o then end\n"
            "end\n")
        d = _walk_collect(cs)
        self.assertEqual(d[("Name", "id")], 2)   # 函数体引用 + attrs 副本
        self.assertEqual(d[("Name", "o")], 1)
        self.assertEqual(d[("Name", "s")], 0)    # 绑定目标不标（样例 F 口径）
        self.assertGreaterEqual(d[("Call", "GetID")], 1)
        self.assertEqual(cs.status, "complete")


class CoverageTest(unittest.TestCase):
    def test_converter_covers_sample_rt_det(self):
        """转换器 rt_det 点（按 节点×方法 计数）⊇ 六张样例手写 rt_det。"""
        zf = zipfile.ZipFile(ZIP)
        zip_sha = sha256_of(ZIP.read_bytes())
        for p in sorted(SAMPLES.glob("*.json")):
            hand = json.loads(p.read_text(encoding="utf-8"))
            auto = convert_sample(p.stem, zf, zip_sha)
            hs, as_ = _rt_points(hand), _rt_points(auto)
            for k, n in hs.items():
                self.assertGreaterEqual(as_.get(k, 0), n,
                                        f"{p.stem}: {k} 手写 {n} 处未命中")


def _rt_points(d):
    """树内 rt_det 节点签名计数：(节点类型, 方法名/标识符)。"""
    out = Counter()

    def walk(x):
        if isinstance(x, dict):
            if x.get("rt_det"):
                k = x.get("node")
                if k == "Call":
                    c = x.get("callee") or {}
                    m = c.get("name") or c.get("id")
                    out[(k, m)] += 1
                elif k == "Invoke":
                    out[(k, x.get("method"))] += 1
                elif k == "Name":
                    out[(k, x.get("id"))] += 1
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)

    walk(d)
    return out


def _walk_collect(cs):
    """CardScript 树内 rt_det 的 Name/Call 计数（GetID 派生断言用）。"""
    return _rt_points(_to_dict(cs))


def _to_dict(cs):
    from script_model.format.base import to_dict
    return to_dict(cs)
