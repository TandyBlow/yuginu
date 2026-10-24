"""Release-grouping end-to-end negatives (reviewer fixtures): sim must stay 0.

夹具纪律：每个负例只保留一条通向误放的通路——循环负例的 Step 置于循环之前、
体内不得再含 Invoke，否则额外障碍会掩盖条件快照错误（上一轮教训）；
闭包体内改写捕获变量、混合字段目标须用 Assign（LocalAssign 是同名局部声明，
证明不了捕获污染）。"""
import unittest

from script_model.wire import receiver_provenance as rp, summon_groups
from script_model.wire.context import effect_refs
from script_model.wire.map import map_script
from script_model.wire.sites import classify, scan_sources

from .test_receiver_provenance import (ORIG, assign, call, field, handler_card,
                                       invoke, name, reassign, script, step,
                                       while_step)


class ReleaseGroupingTests(unittest.TestCase):
    """复核方夹具的端到端分组负例：baseline 0 组，释放后仍须 0 组。"""

    def _counts(self, card_script):
        records = map_script(card_script)
        sites = scan_sources(card_script)
        _cls, _u, record_sites = classify(card_script, sites)
        for record in records:
            record.setdefault("sub_type", "")
            key = (record.get("function"), record.get("span"),
                   record["atom_type"])
            paths = record_sites.get(key, [])
            record["site"] = paths.pop(0) if paths else None
        snaps = rp.build_env(card_script, effect_refs(card_script))

        def release(step, pointer, allowed=()):
            reasons = list(ORIG(step, pointer, allowed))
            if "opaque_invoke" in reasons and all(
                    c == "passed_native" for c in
                    rp.step_invoke_classes(step, pointer, snaps)):
                reasons = [r for r in reasons if r != "opaque_invoke"]
            return reasons

        base_atoms = [dict(a) for a in records]
        sim_atoms = [dict(a) for a in records]
        summon_groups.blockers = ORIG
        base = summon_groups.annotate_protocol(card_script, base_atoms, sites)
        summon_groups.blockers = release
        sim = summon_groups.annotate_protocol(card_script, sim_atoms, sites)
        summon_groups.blockers = ORIG
        return len(base), len(sim)

    def test_mixed_targets_keep_positional_rvalues(self):
        # box.x,g=Duel.GetMatchingGroup(...),cfg.value —— Assign：字段目标，
        # g 按第二右值（cfg.value → unknown）判，不因首右值 native 而错位
        body = [reassign([{"node": "DynIndex", "obj": name("box"),
                           "key": {"node": "Lit", "value": 1}}, "g"],
                         [call("Duel", "GetMatchingGroup"),
                          field("cfg", "value")]),
                step(call("Duel", "SpecialSummonStep",
                          invoke(name("g"), "GetFirst"), name("tp"))),
                step(call("Duel", "SpecialSummonComplete"))]
        self.assertEqual(self._counts(handler_card(body)), (0, 0))

    def test_simultaneous_assign_reads_pre_assignment_env(self):
        # x,g=Duel.X(),x —— g 取赋值前的 x（unknown），不得边写边读拿 native
        body = [assign(["x"], [field("cfg", "value")]),
                step(call("Duel", "SpecialSummonStep", name("g"), name("tp"))),
                reassign(["x", "g"], [call("Duel", "GetMatchingGroup"),
                                      name("x")]),
                step(invoke(name("g"))),
                step(call("Duel", "SpecialSummonComplete"))]
        self.assertEqual(self._counts(handler_card(body)), (0, 0))

    def test_repeat_condition_reads_post_body_env(self):
        # Step 在前：pending 是否存活只由 repeat 条件的分类决定
        body = [step(call("Duel", "SpecialSummonStep", name("g"), name("tp"))),
                {"node": "RepeatStep",
                 "body": {"node": "Block",
                          "body": [reassign(["g"],
                                            [field("cfg", "value")])]},
                 "cond": invoke(name("g"))},
                step(call("Duel", "SpecialSummonComplete"))]
        self.assertEqual(self._counts(handler_card(body)), (0, 0))

    def test_while_condition_survives_no_stale_native(self):
        # while g:custom() do g=cfg.value end —— 条件跨迭代重判
        body = [step(call("Duel", "SpecialSummonStep", name("g"), name("tp"))),
                while_step(invoke(name("g")),
                           reassign(["g"], [field("cfg", "value")])),
                step(call("Duel", "SpecialSummonComplete"))]
        self.assertEqual(self._counts(handler_card(body)), (0, 0))

    def test_table_return_values_cannot_release_grouping(self):
        # local g=table.remove(cfg.values); Step; g:custom(); Complete
        # —— 表元素可为用户对象，返回来源不可证，不得释放分组
        body = [assign(["g"], [call("table", "remove",
                                    field("cfg", "values"))]),
                step(call("Duel", "SpecialSummonStep", name("tp"),
                          name("tp"))),
                step(invoke(name("g"))),
                step(call("Duel", "SpecialSummonComplete"))]
        self.assertEqual(self._counts(handler_card(body)), (0, 0))

    def test_math_and_static_labelobject_cannot_release_grouping(self):
        # math.max/min 单实参、Effect.GetLabelObject(e) 静态 Call——返回值
        # 可为用户对象，不得释放分组
        exprs = [(call("math", "max", field("cfg", "value")), "math.max"),
                 (call("math", "min", field("cfg", "value")), "math.min"),
                 (call("Effect", "GetLabelObject", name("e")),
                  "Effect.GetLabelObject")]
        for expr, label in exprs:
            with self.subTest(expr=label):
                body = [assign(["g"], [expr]),
                        step(call("Duel", "SpecialSummonStep", name("tp"),
                                  name("tp"))),
                        step(invoke(name("g"))),
                        step(call("Duel", "SpecialSummonComplete"))]
                self.assertEqual(self._counts(handler_card(body)), (0, 0))

    def test_closure_call_pollutes_captured_names(self):
        # local h=function() g=cfg.value end（Assign：改写捕获的 g）; h();
        # Step; g:custom(); Complete —— 截断旧分组后不得带过期 native
        body = [assign(["h"], [fn_to_lit([reassign(["g"],
                                                   [field("cfg", "value")])])]),
                step({"node": "Call", "callee": name("h"), "args": []}),
                step(call("Duel", "SpecialSummonStep", name("g"), name("tp"))),
                step(invoke(name("g"))),
                step(call("Duel", "SpecialSummonComplete"))]
        self.assertEqual(self._counts(handler_card(body)), (0, 0))


def fn_to_lit(body):
    return {"node": "FuncLit", "params": [], "varargs": False,
            "body": {"node": "Block", "body": list(body)}}


if __name__ == "__main__":
    unittest.main()
