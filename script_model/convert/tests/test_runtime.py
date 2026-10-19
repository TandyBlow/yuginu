# -*- coding: utf-8 -*-
"""test_runtime — rt_det 生成回归（裁决二口径 A）：方法类别表、消费位/
丢弃位、间接调用、GetID 派生的作用域收窄、样例级位置感知覆盖与 pure 负例。
运行：python -m unittest discover -s script_model/convert/tests -t ."""
import json
import zipfile
from collections import Counter
import unittest

from script_model.convert.align import SAMPLES, ZIP, convert_sample, sha256_of
from script_model.convert.runtime import classify_method
from script_model.convert.tests.test_convert import conv, script

RUNTIME_METHODS = ("SelectMatchingCard", "GetMatchingGroup", "GetCount",
                   "GetLabelObject", "GetCurrentPhase", "CheckPhaseActivity",
                   "GetFieldGroupCount", "GetLocationCount", "SelectTarget",
                   "GetFirst", "GetLabel", "GetID", "TossDice", "AnnounceRace",
                   "AnnounceNumber", "GetFirstTarget", "GetRitualMaterial",
                   "SelectSubGroup")
PURE_METHODS = ("Hint", "SetType", "RegisterEffect", "SetOperationInfo",
                "SetProperty", "SetCountLimit")


class ClassifyTest(unittest.TestCase):
    def test_runtime_methods(self):
        for m in RUNTIME_METHODS:
            self.assertEqual(classify_method(m), "runtime", m)

    def test_action_and_pure(self):
        for m in ("Merge", "Destroy", "SpecialSummonStep", "Draw"):
            self.assertEqual(classify_method(m), "action", m)
        for m in PURE_METHODS:
            self.assertEqual(classify_method(m), "pure", m)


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
        cs = conv(script("\tlocal x=aux.NecroValleyFilter()(c)\n"))
        call = cs.functions["c123456.initial_effect"].body.body[0].values[0]
        self.assertIs(call.rt_det, True)

    def test_getid_scope_edge_cases(self):
        cs = conv(
            "local s,id,o=GetID()\n"
            "local x=id\n"
            "t[id]=1\n"
            "function s.f()\n"
            "\tid=5\n"
            "\tlocal g=function(id) return id end\n"
            "\trepeat\n"
            "\t\tlocal id=7\n"
            "\tuntil id\n"
            "\treturn id\n"
            "end\n")
        top = cs.top_body.body
        self.assertIs(top[1].values[0].rt_det, True)   # GetID 绑定后顶层引用
        self.assertIs(top[2].targets[0].key.rt_det, True)  # 顶层复合目标
        body = cs.functions["s.f"].body.body
        self.assertIs(body[0].targets[0].rt_det, False)    # Assign 顶层 Name
        lit = body[1].values[0].body.body[0].values[0]
        self.assertIs(lit.rt_det, False)                   # 匿名函数参数遮蔽
        self.assertIs(body[2].cond.rt_det, False)          # repeat 条件可见体内 local
        self.assertIs(body[3].values[0].rt_det, True)      # 函数内引用

    def test_getid_scope_narrowed(self):
        cs = conv(
            "local s,id,o=GetID()\n"
            "function c123456.chk(c,id,eg)\n"
            "\treturn id\n"
            "end\n"
            "function c123456.initial_effect(c)\n"
            "\tlocal e1=Effect.CreateEffect(c)\n"
            "\te1:SetProperty(0, id)\n"
            "\tt[id]=1\n"
            "\tdo local id=7 end\n"
            "end\n")
        chk = cs.functions["c123456.chk"]
        init = cs.functions["c123456.initial_effect"]
        self.assertIs(chk.body.body[0].values[0].rt_det, False)     # 参数遮蔽
        self.assertIs(init.body.body[1].expr.args[1].rt_det, True)  # 引用
        self.assertIs(init.body.body[2].targets[0].key.rt_det, True)
        self.assertIs(init.body.body[3].body.body[0].targets[0].rt_det, False)
        top = cs.top_body.body[0]
        self.assertIs(top.targets[1].rt_det, False)   # 绑定目标不标（样例 F）
        self.assertIs(top.values[0].rt_det, True)     # GetID 调用本身


class CoverageTest(unittest.TestCase):
    def test_converter_covers_sample_rt_det_by_position(self):
        """转换器 rt_det 点（节点×方法×最近语句行）⊇ 样例 rt_det（22 点
        初始正例 + regold 并集；改表减标会让本例失败）。"""
        zf = zipfile.ZipFile(ZIP)
        zip_sha = sha256_of(ZIP.read_bytes())
        for p in sorted(SAMPLES.glob("*.json")):
            hand = json.loads(p.read_text(encoding="utf-8"))
            auto = convert_sample(p.stem, zf, zip_sha)
            hs, as_ = _rt_points(hand), _rt_points(auto)
            for key, n in hs.items():
                self.assertGreaterEqual(as_.get(key, 0), n,
                                        f"{p.stem}: {key} 手写 {n} 处未命中")

    def test_pure_methods_unmarked_in_samples(self):
        """pure 类方法在六张转换结果中不得带 rt_det（含语句位写操作）。"""
        zf = zipfile.ZipFile(ZIP)
        zip_sha = sha256_of(ZIP.read_bytes())
        for p in sorted(SAMPLES.glob("*.json")):
            for bad in _pure_marks(convert_sample(p.stem, zf, zip_sha)):
                self.fail(f"{p.stem}: pure 方法 {bad} 被误标 rt_det")


def _rt_points(d):
    """树内 rt_det 节点签名计数：Call/Invoke 带最近语句行，Name 只计标识。"""

    def signature(x, ln):
        k = x.get("node")
        if k == "Call":
            c = x.get("callee") or {}
            return (k, ln, c.get("name") or c.get("id"))
        if k == "Invoke":
            return (k, ln, x.get("method"))
        if k == "Name":
            return (k, ln, x.get("id"))
        return None

    out = Counter()

    def walk(x, ln):
        if isinstance(x, dict):
            sp = x.get("span")
            if isinstance(sp, int):
                ln = sp
            if x.get("rt_det"):
                sig = signature(x, ln)
                if sig:
                    out[sig] += 1
            for v in x.values():
                walk(v, ln)
        elif isinstance(x, list):
            for v in x:
                walk(v, ln)

    walk(d, None)
    return out


def _pure_marks(d):
    """转换结果中被误标 rt_det 的 pure 方法调用签名列表。"""
    bad = []

    def method(x):
        if x.get("node") == "Invoke":
            return x.get("method")
        c = x.get("callee") or {}
        return c.get("name") or c.get("id")

    def walk(x, ln):
        if isinstance(x, dict):
            sp = x.get("span")
            if isinstance(sp, int):
                ln = sp
            if x.get("rt_det") and x.get("node") in ("Call", "Invoke") \
                    and method(x) in PURE_METHODS:
                bad.append(f"L{ln}:{method(x)}")
            for v in x.values():
                walk(v, ln)
        elif isinstance(x, list):
            for v in x:
                walk(v, ln)

    walk(d, None)
    return bad
