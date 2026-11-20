# -*- coding: utf-8 -*-
"""test_scopes — 读侧作用域机回归（c10000040 口径，函数级+文件级统一）：
声明前读仍是常量、内层块遮蔽、参数/循环变量遮蔽、Repeat until 可见体
local。运行：python -m unittest discover -s script_model/convert/tests -t ."""
import unittest

from script_model.convert.tests.test_convert import conv, script
from script_model.format.base import to_dict


def _names(d):
    """→ (ConstRef 名集合, Name id 集合)。"""
    consts, names = set(), []

    def walk(v):
        if isinstance(v, dict):
            if v.get("node") == "ConstRef":
                consts.add(v.get("name"))
            elif v.get("node") == "Name":
                names.append(v.get("id"))
            for c in v.values():
                walk(c)
        elif isinstance(v, list):
            for c in v:
                walk(c)

    walk(d)
    return consts, names


class ScopeMarkTest(unittest.TestCase):
    def test_func_local_read_is_name(self):
        """c10000040 形态：函数内 local WIN_REASON_*，读侧同函数 Name。"""
        cs = conv(script(
            "\tlocal WIN_REASON_CREATORGOD=1\n"
            "\tDuel.Win(tp, WIN_REASON_CREATORGOD)\n"))
        consts, names = _names(to_dict(cs))
        self.assertNotIn("WIN_REASON_CREATORGOD", consts)
        self.assertIn("WIN_REASON_CREATORGOD", names)

    def test_read_before_declaration_stays_const(self):
        cs = conv(script(
            "\tDuel.Win(tp, WIN_REASON_X)\n"
            "\tlocal WIN_REASON_X=WIN_REASON_X\n"
            "\tDuel.Win(tp, WIN_REASON_X)\n"))
        consts, names = _names(to_dict(cs))
        self.assertEqual(consts, {"WIN_REASON_X"})   # 声明前读+右值自读
        self.assertEqual(names.count("WIN_REASON_X"), 2)   # 声明目标+声明后读

    def test_inner_block_shadowing(self):
        cs = conv(script(
            "\tDuel.A(SHADOW_X)\n"
            "\tdo\n"
            "\t\tDuel.B(SHADOW_X)\n"
            "\t\tlocal SHADOW_X=1\n"
            "\t\tDuel.C(SHADOW_X)\n"
            "\tend\n"
            "\tDuel.D(SHADOW_X)\n"))
        consts, names = _names(to_dict(cs))
        self.assertEqual(consts, {"SHADOW_X"})   # 块前/块内声明前/块外
        self.assertEqual(names.count("SHADOW_X"), 2)   # 声明目标+块内声明后

    def test_param_shadowing(self):
        cs = conv(
            "function c123456.f(FLAG)\n"
            "\tDuel.A(FLAG)\n"
            "end\n"
            "function c123456.initial_effect(c)\n"
            "\ttable.sort(g, function(CHAIN) return CHAIN>0 end)\n"
            "end\n")
        consts, names = _names(to_dict(cs))
        self.assertNotIn("FLAG", consts)
        self.assertNotIn("CHAIN", consts)
        self.assertEqual(names.count("FLAG"), 1)
        self.assertEqual(names.count("CHAIN"), 1)

    def test_repeat_until_sees_body_local(self):
        cs = conv(script(
            "\trepeat\n"
            "\t\tlocal RETRY=1\n"
            "\tuntil RETRY>0\n"))
        consts, names = _names(to_dict(cs))
        self.assertNotIn("RETRY", consts)
        self.assertEqual(names.count("RETRY"), 2)   # 声明目标+until 读

    def test_method_body_scope(self):
        """方法定义体（T:foo）同在作用域机覆盖内：文件级 local 读取与
        方法内 local 读取均 Name（评审补漏：Method 曾整体不遍历）。"""
        cs = conv(
            "local WIN_X=1\n"
            "function T:foo(a)\n"
            "\tlocal WIN_Y=2\n"
            "\tDuel.Win(a, WIN_X+WIN_Y)\n"
            "end\n")
        consts, names = _names(to_dict(cs))
        self.assertEqual(consts, set())
        self.assertIn("WIN_X", names)
        self.assertIn("WIN_Y", names)

    def test_true_constant_unaffected(self):
        """无本地绑定的全大写名仍 ConstRef（守卫：打标不误伤）。"""
        cs = conv(script(
            "\te1:SetCategory(CATEGORY_DESTROY+CATEGORY_DAMAGE)\n"))
        consts, names = _names(to_dict(cs))
        self.assertEqual(consts, {"CATEGORY_DESTROY", "CATEGORY_DAMAGE"})


if __name__ == "__main__":
    unittest.main()
