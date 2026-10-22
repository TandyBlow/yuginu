# -*- coding: utf-8 -*-
"""wire 合成夹具负例：嵌套/条件检测、SEARCH 关联验证、范围内缺失分类。

不依赖真库——全部用最小 V2 dict 夹具驱动 map_script/build_report。
"""
import os
import unittest

from .test_wire import _CDB, _STRINGS, _conn


def _call_wrap(*args):
    return {"node": "Call", "callee": {"node": "Field", "obj": _name("s"),
                                       "name": "wrap"}, "args": list(args)}


def _name(i):
    return {"node": "Name", "id": i}


def _lit(v):
    return {"node": "Lit", "value": v}


def _const(n):
    return {"node": "ConstRef", "name": n}


def _duel(method, *args):
    return {"node": "Call",
            "callee": {"node": "Field", "obj": _name("Duel"),
                       "name": method}, "args": list(args)}


def _local(t, v):
    return {"node": "LocalAssign", "targets": [_name(t)], "values": [v]}


def _callstep(e):
    return {"node": "CallStep", "expr": e}


def _fx(body_steps):
    return {"node": "CardScript", "format_version": "2.0", "card_id": 1,
            "kind": "card", "source": {"path": "script/c1.lua"},
            "functions": {"s.initial_effect": {"params": ["c"],
                                               "body": {"node": "Block",
                                                        "body": body_steps}}},
            "effects": []}


class TestMapNegative(unittest.TestCase):
    def test_nested_and_conditional_calls_detected(self):
        # f(Duel.Recover(...)) 嵌套实参与分支条件中的 Destroy 不漏检（P2 负例）
        from script_model.wire import map_script
        body = [
            _callstep(_call_wrap(_duel("Recover", _name("tp"), _lit(300),
                                       _const("REASON_EFFECT")))),
            {"node": "IfStep", "branches": [
                {"node": "Branch",
                 "cond": _duel("Destroy", _name("g"), _const("REASON_EFFECT")),
                 "body": {"node": "Block", "body": []}}]},
        ]
        recs = map_script(_fx(body))
        self.assertEqual(sorted(r["atom_type"] for r in recs),
                         ["DESTROY", "LP_RECOVER"])

    def test_search_requires_deck_linkage(self):
        # 牌组选出的 g1 送墓、墓地选出的 g2 加手：不得判 SEARCH{DECK}
        from script_model.wire import map_script
        body = [
            _local("g1", _duel("SelectMatchingCard", _name("tp"),
                               _name("f"), _name("tp"),
                               _const("LOCATION_DECK"), _lit(0), _lit(1))),
            _callstep(_duel("SendtoGrave", _name("g1"),
                            _const("REASON_EFFECT"))),
            _local("g2", _duel("SelectMatchingCard", _name("tp"),
                               _name("f"), _name("tp"),
                               _const("LOCATION_GRAVE"), _lit(0), _lit(1))),
            _callstep(_duel("SendtoHand", _name("g2"),
                            _const("REASON_EFFECT"))),
        ]
        self.assertEqual(map_script(_fx(body)), [])

    def test_search_binding_resolved_at_call_time(self):
        # 绑定按调用时点解析：后续重绑定不影响先前调用（P2 负例）
        from script_model.wire import map_script
        grave = _duel("SelectMatchingCard", _name("tp"), _name("f"),
                      _name("tp"), _const("LOCATION_GRAVE"), _lit(0), _lit(1))
        deck = _duel("SelectMatchingCard", _name("tp"), _name("f"),
                     _name("tp"), _const("LOCATION_DECK"), _lit(0), _lit(1))
        # 先墓地选卡加手，后 g 重绑牌组选卡：先前加手不得判 DECK 检索
        body_a = [_local("g", grave),
                  _callstep(_duel("SendtoHand", _name("g"),
                                  _const("REASON_EFFECT"))),
                  _local("g", deck)]
        self.assertEqual(map_script(_fx(body_a)), [])
        # 反向：真实检索在前、重绑定在后——不得漏判
        body_b = [_local("g", deck),
                  _callstep(_duel("SendtoHand", _name("g"),
                                  _const("REASON_EFFECT"))),
                  _local("g", grave)]
        recs = map_script(_fx(body_b))
        self.assertEqual([r["linkage"] for r in recs], ["confirmed"])

    def test_alias_freezes_source_at_assignment(self):
        # 别名在赋值时点冻结来源：g1 后续重绑定不影响 g2（P2 负例）
        from script_model.wire import map_script
        deck = _duel("SelectMatchingCard", _name("tp"), _name("f"),
                     _name("tp"), _const("LOCATION_DECK"), _lit(0), _lit(1))
        grave = _duel("SelectMatchingCard", _name("tp"), _name("f"),
                      _name("tp"), _const("LOCATION_GRAVE"), _lit(0), _lit(1))
        # g1=牌组; g2=g1; g1=墓地; SendtoHand(g2) → g2 冻结的是牌组 → confirmed
        body_a = [_local("g1", deck), _local("g2", _name("g1")),
                  _local("g1", grave),
                  _callstep(_duel("SendtoHand", _name("g2"),
                                  _const("REASON_EFFECT")))]
        recs = map_script(_fx(body_a))
        self.assertEqual([r["linkage"] for r in recs], ["confirmed"])
        # 反向冻结墓地 → 可证明非 DECK，无记录
        body_b = [_local("g1", grave), _local("g2", _name("g1")),
                  _local("g1", deck),
                  _callstep(_duel("SendtoHand", _name("g2"),
                                  _const("REASON_EFFECT")))]
        self.assertEqual(map_script(_fx(body_b)), [])

    def test_branch_write_merges_back(self):
        # 分支（含字面量真/repeat）对外层变量的写入合并回流（P2 负例）
        from script_model.wire import map_script
        deck = _duel("SelectMatchingCard", _name("tp"), _name("f"),
                     _name("tp"), _const("LOCATION_DECK"), _lit(0), _lit(1))
        grave = _duel("SelectMatchingCard", _name("tp"), _name("f"),
                      _name("tp"), _const("LOCATION_GRAVE"), _lit(0), _lit(1))
        send = _callstep(_duel("SendtoHand", _name("g"),
                               _const("REASON_EFFECT")))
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

    def test_binding_existence_is_not_known_source(self):
        # 绑定存在≠来源已知：非选卡调用与未知名别名都标 unresolved（P2 负例）
        from script_model.wire import map_script
        body = [
            _local("g", {"node": "Call",
                         "callee": {"node": "Field", "obj": _name("s"),
                                    "name": "makegroup"}, "args": []}),
            _callstep(_duel("SendtoHand", _name("g"),
                            _const("REASON_EFFECT"))),
            _local("h", _name("deck_group")),   # 别名到未知名
            _callstep(_duel("SendtoHand", _name("h"),
                            _const("REASON_EFFECT"))),
        ]
        recs = map_script(_fx(body))
        self.assertEqual([r["linkage"] for r in recs],
                         ["unresolved", "unresolved"])
        self.assertEqual(recs[0]["via"], "g")
        self.assertEqual(recs[1]["via"], "h")

    def test_alias_follow_reaches_deck_select(self):
        # 名字别名限深跟随：g2=g1=DECK 选卡 → confirmed
        from script_model.wire import map_script
        deck = _duel("SelectMatchingCard", _name("tp"), _name("f"),
                     _name("tp"), _const("LOCATION_DECK"), _lit(0), _lit(1))
        body = [_local("g1", deck),
                _local("g2", _name("g1")),
                _callstep(_duel("SendtoHand", _name("g2"),
                                _const("REASON_EFFECT")))]
        recs = map_script(_fx(body))
        self.assertEqual([r["linkage"] for r in recs], ["confirmed"])

    def test_unresolvable_search_linkage_recorded(self):
        # SendtoHand(unk) 绑定未知：linkage=unresolved 保留原始表达式
        from script_model.wire import map_script
        body = [_callstep(_duel("SendtoHand", _name("unk"),
                                _const("REASON_EFFECT")))]
        recs = map_script(_fx(body))
        self.assertEqual(len(recs), 1)
        self.assertEqual(recs[0]["linkage"], "unresolved")
        self.assertEqual(recs[0]["via"], "unk")



class TestReportMissing(unittest.TestCase):
    def test_report_lists_missing_wired_category(self):
        # 范围内缺失：已接线类别文本有而 V2 未检出 → 单列缺口信号（P2 负例）
        from script_model.wire import build_report
        import script_model.wire.report as wr
        orig = wr.map_script
        wr.map_script = lambda d: []
        try:
            rep = build_report(_conn(), _CDB, _STRINGS, (12021072,))
        finally:
            wr.map_script = orig
        c = rep["cards"][0]
        self.assertIn("LP_RECOVER", c["text_missing_wired"])
        self.assertEqual(c["matched"], [])


if __name__ == "__main__":
    unittest.main()
