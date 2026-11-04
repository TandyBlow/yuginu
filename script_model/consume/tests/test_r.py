# -*- coding: utf-8 -*-
"""consume.tests.test_r — 运行时与不透明节点（验收 §3：R2–R4）。

R1/D1 的全池口径由 gate.scan_pool 在真库上核对；本文件验证消费行为：
动作只按执行流触发一次（提升视图不重复求值）、上下文不复用缓存、
派生节点单独记录不入基线、消费不改输入。
"""
import unittest

from . import fx
from .fx import call, field, lit, name


def _rt(d):
    from script_model.consume.gate import _count_rt
    return _count_rt(d)


def rtcall(*a):
    """带 rt_det 标记的引擎读取（③同口径：JSON 出现次数即计数）。"""
    return {**call(field(name("Duel"), "GetFieldGroup"), *a), "rt_det": True}


class TestRuntimeNodes(unittest.TestCase):
    def test_r2_index_and_view_execute_once(self):
        # 同一 SetLabel 同时存在于步骤与 attrs 索引+labels 提升视图：
        # 只按执行流触发一次；提升视图不当独立写操作；输入不变。
        setlabel = {"node": "AttrAction", "span": 7, "set": "SetLabel",
                    "args": [rtcall(lit(0))]}
        d = fx.script(10000011, {"s.initial_effect": fx.init_fn(
            fx.local_(["e1"], [fx.create()]),
            fx.callstep(fx.invoke(name("e1"), "SetLabel", rtcall(lit(0)))),
        )}, [fx.record("e1", creation=fx.create(), attrs=[setlabel],
                       labels=[{"node": "LabelAction", "target": "label",
                                "value": 1}])])
        snap = fx.snapshot(d)
        it = fx.run(d)
        sets = [e for e in it.events if e["kind"] == "set_action"
                and e.get("set") == "SetLabel"]
        self.assertEqual(len(sets), 1)          # 实际动作只一次
        self.assertTrue(fx.unchanged(d, snap))  # 消费后不改输入
        self.assertEqual(_rt(d), 2)             # 步骤+索引两处各计一次

    def test_r3_no_cross_context_cache(self):
        # 相同 handler 两个上下文：分别请求适配值，不复用第一次缓存，
        # 不填 0/false/nil
        d = fx.script(10000012, {
            "s.initial_effect": fx.init_fn(
                fx.local_(["e1"], [fx.create()]),
                fx.local_(["r1"], [call(field(name("s"), "val"),
                                        name("e1"), lit(1))]),
                fx.local_(["r2"], [call(field(name("s"), "val"),
                                        name("e1"), lit(2))]),
            ),
            "s.val": fx.fndef(["e", "tp"],
                              {"node": "ReturnStep", "values": [
                                  call(field(name("tp"), "GetBaseAttack"))]}),
        }, [])
        it = fx.run(d)
        from script_model.consume.evalexpr import Env
        from script_model.consume.values import PendingValue
        e1 = fx.instance_by_var(it, "e1")
        expr = next(s for s in d["functions"]["s.initial_effect"]["body"]["body"]
                    if s["node"] == "LocalAssign"
                    and s["targets"][0]["id"] == "r1")["values"][0]
        env = Env(parent=it.globals)
        env.declare("e1", e1)
        a1 = it._eval_call(expr, env, it.site(None))
        a2 = it._eval_call(expr, env, it.site(None))
        self.assertIsInstance(a1[0], PendingValue)   # 缺适配值→pending
        self.assertIs(a1[0].expr, a2[0].expr)        # 同一源码节点
        self.assertIsNot(a1[0], a2[0])               # 不复用旧值不填 0/nil
        self.assertIsNot(a1[0].site, a2[0].site)     # 求值上下文独立

    def test_r4_derived_recorded_separately(self):
        # clone 继承产生的派生状态单独留账（实例快照+parent 溯源），
        # 原输入 rt 基线不动
        d = fx.script(10000013, {"s.initial_effect": fx.init_fn(
            fx.local_(["e1"], [fx.create()]),
            fx.callstep(fx.invoke(name("e1"), "SetCode", lit("A"))),
            fx.local_(["e2"], [fx.clone_of("e1")]),
        )}, [])
        base = _rt(d)
        self.assertEqual(base, 0)
        it = fx.run(d)
        e2 = fx.instance_by_var(it, "e2")
        self.assertEqual(e2.snapshot.get("SetCode"), ["A"])  # 派生快照留账
        self.assertIs(e2.parent, fx.instance_by_var(it, "e1"))
        self.assertEqual(_rt(d), base)          # 派生不入原输入基线
        derived = [i for i in it.instances if i.parent is not None]
        self.assertEqual(len(derived), 1)       # 派生单独计数


if __name__ == "__main__":
    unittest.main()
