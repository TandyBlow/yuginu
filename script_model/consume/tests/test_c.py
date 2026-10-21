# -*- coding: utf-8 -*-
"""consume.tests.test_c — clone 独立状态与绑定（验收 §1：C1–C8）。

判定读消费执行结果（实例有效槽位/快照/身份），不对照 Lua；
C7 主结果保持 pending、候选路径独立留账；C8 每轮创建独立实例。
"""
import unittest

from . import fx


def _mk(steps, effects=None):
    d = fx.script(10000001, {"s.initial_effect": fx.init_fn(*steps)},
                  effects or [])
    return d, fx.run(d)


def _code(inst):
    v = inst.effective("SetCode")
    return v if isinstance(v, (int, str)) else ("pending" if v else None)


class TestCloneIndependent(unittest.TestCase):
    def test_c1_snapshot_then_rebind(self):
        # e1=Create; e1:SetCode(A); e2=e1:Clone(); e1:SetCode(B); e2:SetRange(X)
        d, it = _mk([
            fx.local_(["e1"], [fx.create()]),
            fx.callstep(fx.invoke(fx.name("e1"), "SetCode", fx.lit("A"))),
            fx.local_(["e2"], [fx.clone_of("e1")]),
            fx.callstep(fx.invoke(fx.name("e1"), "SetCode", fx.lit("B"))),
            fx.callstep(fx.invoke(fx.name("e2"), "SetRange", fx.lit("X"))),
        ])
        e1, e2 = fx.instance_by_var(it, "e1"), fx.instance_by_var(it, "e2")
        self.assertEqual(_code(e1), "B")          # e1.Code=B
        self.assertEqual(_code(e2), "A")          # e2.Code=A（克隆时点快照）
        self.assertEqual(e2.effective("SetRange"), "X")
        self.assertIsNone(e1.effective("SetRange"))  # e1 不获得 X
        self.assertIs(e2.parent, e1)
        self.assertTrue(fx.unchanged(d, fx.snapshot(d)))

    def test_c2_chain_and_effect_clone(self):
        # e2=e1:Clone(); e3=Effect.Clone(e2); 之后 e2:SetCode(C)
        d, it = _mk([
            fx.local_(["e1"], [fx.create()]),
            fx.callstep(fx.invoke(fx.name("e1"), "SetCode", fx.lit("A"))),
            fx.local_(["e2"], [fx.clone_of("e1")]),
            fx.callstep(fx.invoke(fx.name("e2"), "SetCode", fx.lit("B"))),
            fx.local_(["e3"], [fx.call(fx.field(fx.name("Effect"),
                                                "Clone"),
                                       fx.name("e2"))]),
            fx.callstep(fx.invoke(fx.name("e2"), "SetCode", fx.lit("C"))),
        ])
        e1, e2, e3 = (fx.instance_by_var(it, v) for v in ("e1", "e2", "e3"))
        self.assertEqual(_code(e1), "A")
        self.assertEqual(_code(e2), "C")
        self.assertEqual(_code(e3), "B")   # e3 取克隆时点 e2 的状态
        self.assertIs(e3.parent, e2)       # 源实例是 e2，不是 e1

    def test_c3_rebind_splits_identity(self):
        # e1=Create(A); e2=e1:Clone(); e1=Create(B); e3=e1:Clone()
        d, it = _mk([
            fx.local_(["e1"], [fx.create()]),
            fx.callstep(fx.invoke(fx.name("e1"), "SetCode", fx.lit("A"))),
            fx.local_(["e2"], [fx.clone_of("e1")]),
            fx.local_(["e1"], [fx.create()]),
            fx.callstep(fx.invoke(fx.name("e1"), "SetCode", fx.lit("B"))),
            fx.local_(["e3"], [fx.clone_of("e1")]),
        ])
        e2, e3 = fx.instance_by_var(it, "e2"), fx.instance_by_var(it, "e3")
        self.assertEqual(_code(e2.parent), "A")  # 旧 e1
        self.assertEqual(_code(e3.parent), "B")  # 新 e1
        self.assertIsNot(e2.parent, e3.parent)   # 按创建实例区分

    def test_c4_do_block_scope(self):
        # 外层 e=Create(A); do local e=Create(B); inner=e:Clone() end
        d, it = _mk([
            fx.local_(["e"], [fx.create()]),
            fx.callstep(fx.invoke(fx.name("e"), "SetCode", fx.lit("A"))),
            fx.local_(["inner"], []),
            fx.doblock(
                fx.local_(["e"], [fx.create()]),
                fx.callstep(fx.invoke(fx.name("e"), "SetCode", fx.lit("B"))),
                fx.assign(["inner"], [fx.clone_of("e")]),
            ),
            fx.local_(["outer"], [fx.clone_of("e")]),
        ])
        inner, outer = (fx.instance_by_var(it, v) for v in ("inner", "outer"))
        self.assertEqual(_code(inner), "B")
        self.assertEqual(_code(outer), "A")  # 内层绑定退出后不可见

    def test_c5_alias_and_register(self):
        # saved 别名仍指旧源；块外注册关联 out，而非新 source
        d, it = _mk([
            fx.local_(["source"], [fx.create()]),
            fx.callstep(fx.invoke(fx.name("source"), "SetCode", fx.lit("A"))),
            fx.local_(["saved"], [fx.name("source")]),
            fx.local_(["out"], []),
            fx.doblock(fx.assign(["out"],
                                 [fx.call(fx.field(fx.name("Effect"),
                                                   "Clone"),
                                          fx.name("saved"))])),
            fx.local_(["source"], [fx.create()]),
            fx.callstep(fx.invoke(fx.name("source"), "SetCode", fx.lit("B"))),
            fx.callstep(fx.invoke(fx.name("c"), "RegisterEffect",
                                  fx.name("out"))),
        ])
        out, new_src = fx.instance_by_var(it, "out"), it.instances[-1]
        old_src = out.parent
        self.assertEqual(_code(out), "A")
        self.assertEqual(len(out.registrations), 1)   # 注册挂在 out 上
        self.assertEqual(len(new_src.registrations), 0)
        self.assertEqual(len(old_src.registrations), 0)

    def test_c6_handler_and_labelobject_refs(self):
        # e2 继承 op1 与 group1 引用；源后续改动不回写 clone
        d = fx.script(10000002, {
            "s.initial_effect": fx.init_fn(
                fx.local_(["e1"], [fx.create()]),
                fx.local_(["group1"], [fx.call(fx.field(
                    fx.name("Duel"), "GetFieldGroup"), fx.lit(0))]),
                fx.callstep(fx.invoke(fx.name("e1"), "SetOperation",
                                      fx.field(fx.name("s"), "op1"))),
                fx.callstep(fx.invoke(fx.name("e1"), "SetLabelObject",
                                      fx.name("group1"))),
                fx.local_(["e2"], [fx.clone_of("e1")]),
                fx.callstep(fx.invoke(fx.name("e1"), "SetOperation",
                                      fx.field(fx.name("s"), "op2"))),
                fx.callstep(fx.invoke(fx.name("e1"), "SetLabelObject",
                                      fx.name("group1"))),
            ),
            "s.op1": fx.fndef(["e", "c"]),
            "s.op2": fx.fndef(["e", "c"]),
        }, [])
        it = fx.run(d)
        e1, e2 = fx.instance_by_var(it, "e1"), fx.instance_by_var(it, "e2")
        g1 = e1.effective("SetLabelObject")
        self.assertIs(e2.effective("SetLabelObject"), g1)  # 引用身份保持
        self.assertEqual(e2.handler_map()["operation"].name, "s.op1")
        self.assertEqual(e1.handler_map()["operation"].name, "s.op2")

    def test_c7_runtime_cond_stays_pending(self):
        # runtime 条件绑定 A/B 再 clone：不得声称得到确定的 A 或 B
        cond = fx.call(fx.field(fx.name("Duel"), "GetFieldGroup"), fx.lit(0))
        d = fx.script(10000003, {"s.initial_effect": fx.init_fn(
            fx.local_(["e1"], [fx.create()]),
            fx.ifstep(cond,
                      fx.callstep(fx.invoke(fx.name("e1"), "SetCode",
                                            fx.lit("A")))),
            fx.local_(["e2"], [fx.clone_of("e1")]),
        )}, [])
        it = fx.run(d)
        self.assertEqual(it.halted, "branch_cond_pending")
        kinds = [e["kind"] for e in it.events]
        self.assertIn("pending_cond", kinds)
        self.assertNotIn("clone", kinds)      # 不伪造确定路径
        self.assertIsNone(it.claimed.get("e2"))
        e1 = fx.instance_by_var(it, "e1")
        self.assertIsNone(e1.effective("SetCode"))  # A/B 均未声称

    def test_c8_loop_independent_instances(self):
        # 相同创建点执行三轮：每轮独立实例与标签，不合并 span。
        fornum = {"node": "ForNumStep", "var": "i", "start": fx.lit(1),
                  "stop": fx.lit(3), "body": fx.block(
                      fx.local_(["ei"], [fx.clone_of("e1")]),
                      fx.callstep(fx.invoke(fx.name("ei"), "SetLabel",
                                            fx.name("i"))))}
        d = fx.script(10000004, {"s.initial_effect": fx.init_fn(
            fx.local_(["e1"], [fx.create()]), fornum)}, [])
        it = fx.run(d)
        self.assertIsNone(it.halted)
        self.assertEqual(len(it.instances), 4)
        source, *clones = it.instances
        self.assertEqual([i.effective("SetLabel") for i in clones], [1, 2, 3])
        self.assertEqual(len({i.id for i in clones}), 3)
        self.assertTrue(all(i.parent is source for i in clones))
        self.assertIsNone(source.effective("SetLabel"))


if __name__ == "__main__":
    unittest.main()
