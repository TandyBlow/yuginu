# -*- coding: utf-8 -*-
"""test_expr — 表达式映射与 OpInfo 提升回归：位运算/整除/按位非、分号与
块内点路径函数名、CATEGORY 和式展开。运行：
python -m unittest discover -s script_model/convert/tests -t ."""
import unittest

from script_model.convert.tests.test_convert import conv, script
from script_model.format.base import to_dict


class ExprTest(unittest.TestCase):
    def test_bitwise_floordiv_and_bnot(self):
        cs = conv(script(
            "\tlocal x=a&b|c~d<<e>>f\n"
            "\tlocal y=g//h\n"
            "\tlocal z=~i\n"))
        ops, unops = set(), set()

        def walk(v):
            if isinstance(v, dict):
                if v.get("node") == "BinOp":
                    ops.add(v["op"])
                elif v.get("node") == "UnOp":
                    unops.add(v["op"])
                for c in v.values():
                    walk(c)
            elif isinstance(v, list):
                for c in v:
                    walk(c)

        walk(to_dict(cs))
        self.assertEqual(ops, {"&", "|", "~", "<<", ">>", "//"})
        self.assertEqual(unops, {"~"})

    def test_block_dotted_function_and_semicolons(self):
        cs = conv(script(
            "\tfunction aux.foo.bar(x) return x end;\n"
            "\tlocal y=1;\n"
            "\treturn y;\n"))
        body = cs.functions["c123456.initial_effect"].body.body
        self.assertEqual(body[0].name, "aux.foo.bar")
        self.assertEqual([type(x).__name__ for x in body[1:]],
                         ["LocalAssign", "ReturnStep"])

    def test_opinfo_category_sum(self):
        cs = conv(
            "function c123456.initial_effect(c)\n"
            "\tlocal e=Effect.CreateEffect(c)\n"
            "\te:SetOperation(c123456.op)\n"
            "\tc:RegisterEffect(e)\n"
            "end\n"
            "function c123456.op(e,tp,eg,ep,ev,re,r,rp)\n"
            "\tDuel.SetOperationInfo(0,"
            "CATEGORY_DESTROY+CATEGORY_SPECIAL_SUMMON,nil,0,0,0)\n"
            "end\n")
        self.assertEqual(cs.effects[0].op_info[0].categories,
                         ["CATEGORY_DESTROY", "CATEGORY_SPECIAL_SUMMON"])

    def test_lvalue_targets_stay_name(self):
        cs = conv(script(
            "\tlocal WIN_X=0x13\n"
            "\tWIN_Y=1\n"
            "\tT[CONST_K]=1\n"))
        d = to_dict(cs)
        nodes = []

        def walk(v):
            if isinstance(v, dict):
                nodes.append(v)
                for c in v.values():
                    walk(c)
            elif isinstance(v, list):
                for c in v:
                    walk(c)

        walk(d)
        la = next(n for n in nodes if n.get("node") == "LocalAssign")
        self.assertEqual(la["targets"][0]["node"], "Name")     # 非 ConstRef
        asg = next(n for n in nodes if n.get("node") == "Assign"
                   and n.get("targets"))
        self.assertEqual(asg["targets"][0]["node"], "Name")
        dyn = next(n for n in nodes if n.get("node") == "DynIndex")
        self.assertEqual(dyn["key"]["node"], "ConstRef")   # key 是读取：真常量

    def test_file_scope_caps_local_reads_are_name(self):
        cs = conv(
            "local WIN_X=0x13\n" + script(
                "\tlocal e1=Effect.CreateEffect(c)\n"
                "\te1:SetProperty(WIN_X, 1)\n"))
        consts = []

        def walk(v):
            if isinstance(v, dict):
                if v.get("node") == "ConstRef" and                         v.get("name") == "WIN_X":
                    consts.append(v)
                for c in v.values():
                    walk(c)
            elif isinstance(v, list):
                for c in v:
                    walk(c)

        walk(to_dict(cs))
        self.assertEqual(consts, [])   # 读侧修正：本地绑定非引擎常量
