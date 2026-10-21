"""C7 的条件快照与 C8 循环边界：实例、控制流、预算和不可变。"""
import unittest

from . import fx


def binop(op, lhs, rhs):
    return {"node": "BinOp", "op": op, "lhs": lhs, "rhs": rhs}


class TestControl(unittest.TestCase):
    def run_steps(self, *steps):
        d = fx.script(10000041, {"s.initial_effect": fx.init_fn(*steps)}, [])
        snap = fx.snapshot(d)
        it = fx.run(d)
        self.assertTrue(fx.unchanged(d, snap))
        return it

    def test_c7_conditional_clone_snapshots_keep_both_paths(self):
        branch = fx.ifstep(fx.call(fx.name("unknown_condition")),
                           fx.local_(["e"], [fx.create()]))
        # 外部 source 在两条路径上重绑定为不同实例，随后在各路径克隆。
        branch["branches"][0]["body"] = fx.block(
            fx.assign(["source"], [fx.create()]),
            fx.callstep(fx.invoke(fx.name("source"), "SetCode", fx.lit("A"))))
        branch["orelse"] = fx.block(
            fx.assign(["source"], [fx.create()]),
            fx.callstep(fx.invoke(fx.name("source"), "SetCode", fx.lit("B"))))
        it = self.run_steps(fx.local_(["source"], []), branch,
                            fx.local_(["out"], [fx.clone_of("source")]))
        self.assertEqual(it.halted, "branch_cond_pending")
        self.assertEqual(it.instances, [])
        self.assertEqual(len(it.alternatives), 2)
        clones = [fx.instance_by_var(b, "out") for b in it.alternatives]
        self.assertEqual({e.effective("SetCode") for e in clones}, {"A", "B"})
        self.assertEqual({e.path_cond[0]["holds"] for e in clones}, {True, False})
        self.assertTrue(all(b.halted is None for b in it.alternatives))
        self.assertIsNot(clones[0].parent, clones[1].parent)
        self.assertFalse(it.path_limit_reached)

    def test_descending_loop_break_keeps_outer_binding(self):
        loop = {"node": "ForNumStep", "var": "i", "start": fx.lit(3),
                "stop": fx.lit(1), "step": fx.lit(-1), "body": fx.block(
                    fx.local_(["clone"], [fx.clone_of("source")]),
                    fx.callstep(fx.invoke(fx.name("clone"), "SetLabel", fx.name("i"))),
                    fx.ifstep(binop("==", fx.name("i"), fx.lit(2)),
                              {"node": "BreakStep"}))}
        it = self.run_steps(fx.local_(["source"], [fx.create()]),
                            fx.local_(["i"], [fx.lit(99)]), loop,
                            fx.callstep(fx.invoke(fx.name("source"), "SetLabel", fx.name("i"))))
        self.assertIsNone(it.halted)
        self.assertEqual([e.effective("SetLabel") for e in it.instances], [99, 3, 2])

    def test_repeat_until_sees_body_local_and_while_break(self):
        it = self.run_steps(fx.local_(["n"], [fx.lit(0)]),
            {"node": "RepeatStep", "body": fx.block(
                fx.assign(["n"], [binop("+", fx.name("n"), fx.lit(1))]),
                fx.local_(["done"], [binop(">=", fx.name("n"), fx.lit(2))])),
             "cond": fx.name("done")},
            {"node": "WhileStep", "cond": fx.lit(True), "body": fx.block(
                fx.local_(["e"], [fx.create()]),
                fx.callstep(fx.invoke(fx.name("e"), "SetLabel", fx.name("n"))),
                {"node": "BreakStep"})})
        self.assertIsNone(it.halted)
        self.assertEqual(len(it.instances), 1)
        self.assertEqual(it.instances[0].effective("SetLabel"), 2)

    def test_ipairs_and_varargs_preserve_iteration_values(self):
        values = {"node": "TableLit", "entries": [
            {"node": "TableEntry", "value": fx.lit(v)} for v in (4, 7, 9)]}
        it = self.run_steps({"node": "ForInStep", "targets": ["idx", "value"],
            "iter_exprs": [fx.call(fx.name("ipairs"), values)], "body": fx.block(
                fx.local_(["e"], [fx.create()]),
                fx.callstep(fx.invoke(fx.name("e"), "SetLabel", fx.name("value"))))})
        self.assertIsNone(it.halted)
        self.assertEqual([e.effective("SetLabel") for e in it.instances], [4, 7, 9])

    def test_unknown_bounds_and_iterator_remain_pending(self):
        for loop in [
            {"node": "ForNumStep", "var": "i", "start": fx.lit(1),
             "stop": fx.call(fx.name("unknown")), "body": fx.block()},
            {"node": "ForInStep", "targets": ["v"],
             "iter_exprs": [fx.call(fx.name("unknown"))], "body": fx.block()},
        ]:
            it = self.run_steps(loop)
            self.assertIn(it.halted, ("loop_bounds_pending", "iterator_pending"))
            self.assertEqual(it.instances, [])

    def test_empty_infinite_loop_hits_budget(self):
        it = self.run_steps({"node": "WhileStep", "cond": fx.lit(True), "body": fx.block()})
        self.assertEqual(it.halted, "budget_exceeded")

    def test_unknown_loop_condition_caps_paths(self):
        it = self.run_steps({"node": "WhileStep", "cond": fx.call(fx.name("unknown")),
                             "body": fx.block()})
        self.assertTrue(it.path_limit_reached)
        self.assertTrue(any(b.halted == "branch_cond_pending" for b in it.alternatives))

    def test_zero_step_and_goto_are_explicit(self):
        for step, reason in [
            ({"node": "ForNumStep", "var": "i", "start": fx.lit(1),
              "stop": fx.lit(3), "step": fx.lit(0), "body": fx.block()}, "loop_step_zero"),
            ({"node": "GotoStep", "label": "x"}, "unsupported_control_flow")]:
            self.assertEqual(self.run_steps(step).halted, reason)
