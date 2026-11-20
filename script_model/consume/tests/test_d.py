# -*- coding: utf-8 -*-
"""consume.tests.test_d — 不透明注册（验收 §3：D2–D3）。

当前池输入 unresolved_register=0（D1 由 gate 在真库核对）；合成样例允许
大于 0，验证向前兼容：保留原调用、实参表达式、via 与位置，不挂到最近
创建的效果，不静默丢弃。
"""
import unittest

from . import fx
from .fx import call, field, lit, name


def _unresolved(it):
    return it.unresolved


def _kinds(it, kind):
    return [e for e in it.events if e["kind"] == kind]


class TestOpaqueRegister(unittest.TestCase):
    def test_d2_register_of_non_effect(self):
        # c:RegisterEffect(get_effect())：输出不透明注册，保留调用与位置
        d = fx.script(10000021, {
            "s.initial_effect": fx.init_fn(
                fx.local_(["e1"], [fx.create()]),
                fx.callstep(fx.invoke(name("c"), "RegisterEffect",
                                      call(field(name("s"), "mk")))),
            ),
            "s.mk": fx.fndef(["c"],
                             {"node": "ReturnStep", "values": [
                                 call(field(name("Duel"),
                                            "GetFieldGroup"), lit(0))]}),
        }, [fx.record("e1", creation=fx.create())])
        it = fx.run(d)
        self.assertEqual(len(_unresolved(it)), 1)
        u = _unresolved(it)[0]
        self.assertEqual(u["reason"], "arg_not_effect")
        self.assertEqual(u["call"]["node"], "Invoke")
        self.assertEqual(u["call"]["method"], "RegisterEffect")
        self.assertEqual(u["call"]["obj"], name("c"))   # 目标表达式保留
        self.assertEqual(len(_kinds(it, "register_unresolved")), 1)
        # 不归给最近创建的效果：e1 无注册
        e1 = fx.instance_by_var(it, "e1")
        self.assertEqual(e1.registrations, [])

    def test_d3a_receiver_expression_preserved(self):
        # tc:RegisterEffect(unknown)：tc 目标表达式随调用保留
        tcexpr = call(field(name("Duel"), "SelectMatchingCard"), lit(0))
        d = fx.script(10000022, {"s.initial_effect": fx.init_fn(
            fx.local_(["tc"], [tcexpr]),
            fx.local_(["unk"], [call(field(name("Duel"), "GetFieldGroup"),
                                     lit(1))]),
            fx.callstep(fx.invoke(name("tc"), "RegisterEffect",
                                  name("unk"))),
        )}, [])
        it = fx.run(d)
        self.assertEqual(len(_unresolved(it)), 1)
        u = _unresolved(it)[0]
        self.assertEqual(u["reason"], "opaque_receiver")
        self.assertEqual(u["call"]["obj"], name("tc"))  # tc 目标表达式保真
        self.assertTrue(fx.unchanged(d, fx.snapshot(d)))

    def test_d3b_duel_register_with_player_target(self):
        # Duel.RegisterEffect(unknown, tp)：tp 实参表达式保留
        tpexpr = call(field(name("Duel"), "GetTurnPlayer"))
        d = fx.script(10000023, {"s.initial_effect": fx.init_fn(
            fx.local_(["unk"], [call(field(name("Duel"), "GetFieldGroup"),
                                     lit(1))]),
            fx.callstep(call(field(name("Duel"), "RegisterEffect"),
                             name("unk"), tpexpr)),
        )}, [])
        it = fx.run(d)
        self.assertEqual(len(_unresolved(it)), 1)
        u = _unresolved(it)[0]
        self.assertEqual(u["reason"], "opaque_register")
        args = u["call"]["args"]
        self.assertEqual(args[0]["node"], "Name")     # unknown 保留
        self.assertEqual(args[1]["node"], "Call")     # tp 表达式保留

    def test_d3c_duel_register_of_known_effect(self):
        # 已解析效果经 Duel.RegisterEffect：正常注册事件，不算不透明
        d = fx.script(10000024, {"s.initial_effect": fx.init_fn(
            fx.local_(["e1"], [fx.create()]),
            fx.callstep(call(field(name("Duel"), "RegisterEffect"),
                             name("e1"), lit(0))),
        )}, [])
        it = fx.run(d)
        self.assertEqual(_unresolved(it), [])
        e1 = fx.instance_by_var(it, "e1")
        self.assertEqual(e1.registrations[0]["via"], "Duel.RegisterEffect")


if __name__ == "__main__":
    unittest.main()
