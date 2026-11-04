# -*- coding: utf-8 -*-
"""wire 控制流与时点语义负例：分支必然性、多目标赋值、条件 span。

不依赖真库——最小 V2 dict 夹具驱动 map_script；夹具 helpers 复用
test_wire_negative。
"""
import unittest

from .test_wire_negative import (_callstep, _const, _duel, _fx, _lit,
                                 _local, _name)


def _select(loc):
    return _duel("SelectMatchingCard", _name("tp"), _name("f"), _name("tp"),
                 _const(loc), _lit(0), _lit(1))


def _send(var):
    return _callstep(_duel("SendtoHand", _name(var),
                           _const("REASON_EFFECT")))


class TestBranchMerge(unittest.TestCase):
    def test_branch_write_merges_back(self):
        # 分支（含字面量真/repeat）对外层变量的写入合并回流（P2 负例）
        from .test_wire_negative import search_records as map_script
        deck, grave = _select("LOCATION_DECK"), _select("LOCATION_GRAVE")
        send = _send("g")
        # g=牌组; if true then g=墓地 end; 加手 → 不得 confirmed
        body_a = [_local("g", deck),
                  {"node": "IfStep", "branches": [
                      {"node": "Branch", "cond": _lit(True),
                       "body": {"node": "Block",
                                "body": [_local("g", grave)]}}]},
                  send]
        self.assertEqual(map_script(_fx(body_a)), [])
        # repeat 内改写同样回流（先行至少一次）→ 不得 confirmed
        body_b = [_local("g", deck),
                  {"node": "RepeatStep",
                   "body": {"node": "Block", "body": [_local("g", grave)]},
                   "cond": _lit(True)},
                  send]
        self.assertEqual(map_script(_fx(body_b)), [])
        # 反向：分支把墓地改回牌组 → confirmed 在场
        body_c = [_local("g", grave),
                  {"node": "IfStep", "branches": [
                      {"node": "Branch", "cond": _lit(True),
                       "body": {"node": "Block",
                                "body": [_local("g", deck)]}}]},
                  send]
        recs = map_script(_fx(body_c))
        self.assertEqual([r["linkage"] for r in recs], ["confirmed"])


class TestBranchCertainty(unittest.TestCase):
    def test_else_under_open_condition_merges_unknown(self):
        # 开放条件下两条路径都可能执行，写入来源不同合并 UNKNOWN（P2）
        from .test_wire_negative import search_records as map_script
        deck, grave = _select("LOCATION_DECK"), _select("LOCATION_GRAVE")

        def _if(then_sel, else_sel):
            return {"node": "IfStep", "branches": [
                {"node": "Branch", "cond": _name("cond"),
                 "body": {"node": "Block",
                          "body": [_local("g", then_sel)]}}],
                "orelse": {"node": "Block",
                           "body": [_local("g", else_sel)]}}

        # then=牌组 else=墓地：不得 confirmed
        body_a = [_if(deck, grave), _send("g")]
        self.assertEqual([r["linkage"] for r in map_script(_fx(body_a))],
                         ["unresolved"])
        # 反向 then=墓地 else=牌组：同样不得 confirmed，也不得无记录
        body_b = [_if(grave, deck), _send("g")]
        self.assertEqual([r["linkage"] for r in map_script(_fx(body_b))],
                         ["unresolved"])
        # 全部分支写入且来源相同 → 保留
        body_c = [_if(deck, deck), _send("g")]
        self.assertEqual([r["linkage"] for r in map_script(_fx(body_c))],
                         ["confirmed"])

    def test_elseif_true_after_open_condition_not_certain(self):
        # elseif true 前存在开放条件：该分支不必然执行（P2）
        from .test_wire_negative import search_records as map_script
        deck, grave = _select("LOCATION_DECK"), _select("LOCATION_GRAVE")
        # cond 开放 + elseif true 改墓地：两分支合并 UNKNOWN → unresolved
        body_a = [{"node": "IfStep", "branches": [
            {"node": "Branch", "cond": _name("cond"),
             "body": {"node": "Block", "body": [_local("g", deck)]}},
            {"node": "Branch", "cond": _lit(True),
             "body": {"node": "Block", "body": [_local("g", grave)]}}]},
            _send("g")]
        self.assertEqual([r["linkage"] for r in map_script(_fx(body_a))],
                         ["unresolved"])
        # 其前全为字面量假时 elseif true 才必然：墓地可证明非检索无记录
        body_b = [{"node": "IfStep", "branches": [
            {"node": "Branch", "cond": _lit(False),
             "body": {"node": "Block", "body": [_local("g", deck)]}},
            {"node": "Branch", "cond": _lit(True),
             "body": {"node": "Block", "body": [_local("g", grave)]}}]},
            _send("g")]
        self.assertEqual(map_script(_fx(body_b)), [])


class TestAssignTimepoint(unittest.TestCase):
    def test_multi_assign_evaluates_all_rhs_before_writes(self):
        # a,b=b,a 交换：全部 RHS 基于旧绑定求值后才统一写入（P2）
        from .test_wire_negative import search_records as map_script
        deck, grave = _select("LOCATION_DECK"), _select("LOCATION_GRAVE")
        swap = {"node": "Assign", "targets": [_name("g1"), _name("g2")],
                "values": [_name("g2"), _name("g1")]}
        # g1=牌组; g2=墓地; 交换后 g2=牌组 → confirmed
        body_a = [_local("g1", deck), _local("g2", grave), swap, _send("g2")]
        self.assertEqual([r["linkage"] for r in map_script(_fx(body_a))],
                         ["confirmed"])
        # 反向初始：交换后 g2=墓地 → 可证明非 DECK，无记录
        body_b = [_local("g1", grave), _local("g2", deck), swap, _send("g2")]
        self.assertEqual(map_script(_fx(body_b)), [])

    def test_assign_value_shortfall_drops_stale_source(self):
        # 目标多于值：补 nil 的目标不得沿用旧绑定（时点后已非原组）
        from .test_wire_negative import search_records as map_script
        body = [_local("g2", _select("LOCATION_DECK")),
                {"node": "Assign", "targets": [_name("g"), _name("g2")],
                 "values": [_name("g")]},
                _send("g2")]
        recs = map_script(_fx(body))
        self.assertEqual([r["linkage"] for r in recs], ["unresolved"])


class TestCondSpan(unittest.TestCase):
    def test_branch_condition_uses_step_span(self):
        # 分支条件内调用 span 传外围 IfStep（表达式节点无 span）（P2）
        from script_model.wire import map_script
        body = [{"node": "IfStep", "span": 73, "branches": [
            {"node": "Branch",
             "cond": _duel("Recover", _name("tp"), _lit(300),
                           _const("REASON_EFFECT")),
             "body": {"node": "Block", "body": []}}]}]
        recs = map_script(_fx(body))
        self.assertEqual([(r["atom_type"], r["span"]) for r in recs],
                         [("LP_RECOVER", 73)])


class TestSourceInterning(unittest.TestCase):
    def test_same_source_across_distinct_selects_confirms(self):
        # 两分支各自 LOCATION_DECK 选卡（不同节点对象）：语义同源驻留后合并
        # → confirmed（全池 c91188343 形态，P2 负例）
        from .test_wire_negative import search_records as map_script
        deck_a, deck_b = _select("LOCATION_DECK"), _select("LOCATION_DECK")
        body = [{"node": "IfStep", "branches": [
            {"node": "Branch", "cond": _name("cond"),
             "body": {"node": "Block", "body": [_local("g", deck_a)]}}],
            "orelse": {"node": "Block", "body": [_local("g", deck_b)]}},
            _send("g")]
        recs = map_script(_fx(body))
        self.assertEqual([r["linkage"] for r in recs], ["confirmed"])

    def test_same_nondeck_source_across_distinct_selects(self):
        # 两分支各自 LOCATION_MZONE 选卡：语义同源可证明非检索 → 无记录
        # （全池 c17719582/c21050476/c70538272 形态，不得残留 unresolved）
        from .test_wire_negative import search_records as map_script
        mz_a, mz_b = _select("LOCATION_MZONE"), _select("LOCATION_MZONE")
        body = [{"node": "IfStep", "branches": [
            {"node": "Branch", "cond": _name("cond"),
             "body": {"node": "Block", "body": [_local("g", mz_a)]}}],
            "orelse": {"node": "Block", "body": [_local("g", mz_b)]}},
            _send("g")]
        self.assertEqual(map_script(_fx(body)), [])


class TestBindingInvariant(unittest.TestCase):
    def test_merge_binding_is_unknown_not_none(self):
        # while 体首绑写不入分支子绑定：merge 缺省取 UNKNOWN 不落 None（P2）
        from script_model.wire import walk

        def while_g(val):
            return {"node": "WhileStep", "cond": _lit(True),
                    "body": {"node": "Block", "body": [
                        {"node": "Assign", "targets": [_name("g")],
                         "values": [val]}]}}

        body = [{"node": "IfStep", "branches": [
            {"node": "Branch", "cond": _name("c1"),
             "body": {"node": "Block", "body": [while_g(_name("gval"))]}}],
            "orelse": {"node": "Block",
                       "body": [while_g(_name("other"))]}}]
        bindings = {}
        walk.visit({"node": "Block", "body": body}, bindings,
                   lambda e, sp, b: None, lambda v, b: v)
        self.assertIn("g", bindings)
        self.assertIs(bindings["g"], walk.UNKNOWN)


if __name__ == "__main__":
    unittest.main()
