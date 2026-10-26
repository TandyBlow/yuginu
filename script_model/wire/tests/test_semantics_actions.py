# -*- coding: utf-8 -*-
"""step-3 动作细分：六种族×维三态正例、判据边界、无维族、脚本级错误。"""
import unittest

from .export_fixtures import _card, _step
from .test_export_sem import TP, _fn, _op
from .test_receiver_provenance import call, name


def duel(method, *args):
    return call("Duel", method, *args)


def const(n):
    return {"node": "ConstRef", "name": n}


def lit(v):
    return {"node": "Lit", "value": v}


def card_with(cid, *steps, unexplained=None):
    """标准适用卡：tp 参数 handler。"""
    c = _op(cid, *steps)
    if unexplained:
        c["unexplained_ids"] = unexplained
    return c


PREP = None


def prep(script):
    """与 actions_run 同源：_records 取候选记录与 site。"""
    from script_model.wire.semantics import _records
    return _records(script)


class DimensionTests(unittest.TestCase):
    def _states(self, script, atom_type):
        from script_model.wire.actions import dimension_states
        for record in prep(script):
            if record["atom_type"] == atom_type:
                return dimension_states(script, record["site"], atom_type)
        self.fail(f"no {atom_type} record")

    def test_six_family_dim_combos_const(self):
        # SEND_TO_DECK/sequence=args[2]、BANISH/position=args[1]
        s = card_with(1, _step(duel("SendtoDeck", name("g"), name("tp"),
                                    const("SEQ_DECKTOP"),
                                    const("REASON_EFFECT"))))
        st, _ = self._states(s, "SEND_TO_DECK")
        self.assertEqual(st, {
            "sequence": {"value": "SEQ_DECKTOP",
                         "ptr": "/functions/c1.op/body/body/0/expr/args/2",
                         "lit": "const"}})
        s = card_with(2, _step(duel("Remove", name("g"),
                                    const("POS_FACEUP"),
                                    const("REASON_EFFECT"))))
        st, _ = self._states(s, "BANISH")
        self.assertEqual(st["position"], {
            "value": "POS_FACEUP",
            "ptr": "/functions/c2.op/body/body/0/expr/args/1",
            "lit": "const"})

    def test_summon_two_dims_slot_discrimination(self):
        # 相邻实参不同值：position=args[6] 与 summon_type=args[1] 不得错位
        s = card_with(3, _step(duel("SpecialSummon", name("c"),
                                    const("SUMMON_TYPE_XYZ"),
                                    name("tp"), name("tc"), lit(False),
                                    lit(False),
                                    const("POS_FACEDOWN_DEFENSE"),
                                    const("POS_FACEUP"))))
        st, kinds = self._states(s, "SPECIAL_SUMMON")
        self.assertEqual(st["summon_type"]["value"], "SUMMON_TYPE_XYZ")
        self.assertEqual(st["position"]["value"], "POS_FACEDOWN_DEFENSE")
        self.assertEqual(st["position"]["ptr"],
                         "/functions/c3.op/body/body/0/expr/args/6")
        self.assertEqual(kinds["position"], "ConstRef")

    def test_three_states_and_judgement_edges(self):
        # 数字 Lit 与显式 nil 是 non_literal（保留 ptr）；missing 无悬空指针
        s = card_with(4, _step(duel("Remove", name("g"), lit(1),
                                    const("REASON_EFFECT"))))
        st, _ = self._states(s, "BANISH")
        self.assertEqual(st["position"], {"value": None,
                                          "ptr": "/functions/c4.op/body/"
                                                 "body/0/expr/args/1",
                                          "lit": "non_literal"})
        s = card_with(5, _step(duel("Remove", name("g"), lit(None),
                                    const("REASON_EFFECT"))))
        st, kinds = self._states(s, "BANISH")
        self.assertEqual(st["position"]["lit"], "non_literal")
        self.assertEqual(kinds["position"], "Lit")
        s = card_with(6, _step(duel("SpecialSummonStep", name("c"),
                                    const("SUMMON_TYPE_RITUAL"),
                                    name("tp"), name("tc"), lit(False),
                                    lit(False))))
        st, _ = self._states(s, "SPECIAL_SUMMON_STEP")
        self.assertEqual(st["position"], {"value": None, "ptr": None,
                                          "lit": "missing"})

    def test_non_const_roots_and_spelling(self):
        # Name 同名常量、BinOp 内嵌 ConstRef 均为 non_literal；拼写变体照录
        binop = {"node": "BinOp", "op": "+", "lhs": const("A"),
                 "rhs": const("B")}
        s = card_with(7, _step(duel("Remove", name("g"),
                                    name("POS_FACEUP"),
                                    const("REASON_EFFECT"))),
                      _step(duel("Remove", name("g"), binop,
                                 const("REASON_EFFECT"))),
                      _step(duel("Remove", name("g"),
                                 const("POS_DEFENSE"),
                                 const("REASON_EFFECT"))))
        rows = [r for r in prep(s) if r["atom_type"] == "BANISH"]
        self.assertEqual(len(rows), 3)
        from script_model.wire.actions import dimension_states
        st1, kinds1 = dimension_states(s, rows[0]["site"], "BANISH")
        self.assertEqual((st1["position"]["lit"],
                          st1["position"]["value"]), ("non_literal", None))
        self.assertEqual(kinds1["position"], "Name")
        st2, kinds2 = dimension_states(s, rows[1]["site"], "BANISH")
        self.assertEqual(st2["position"]["lit"], "non_literal")
        self.assertEqual(kinds2["position"], "BinOp")  # 内嵌 ConstRef 不求值
        st3, _ = dimension_states(s, rows[2]["site"], "BANISH")
        self.assertEqual(st3["position"]["value"], "POS_DEFENSE")
        # Invoke 形态的调用节点（单元级直接喂节点）
        from script_model.wire.actions import _duel_api
        inv = {"node": "Invoke", "obj": name("Duel"), "method": "Remove",
               "args": [name("g"), const("POS_FACEDOWN"),
                        const("REASON_EFFECT")]}
        try:
            self.assertIs(_duel_api(inv, "BANISH"), inv)
        except ValueError as exc:  # Invoke 双形态必须接受（池内有该形态）
            self.fail(f"Invoke 形态调用不得拒收: {exc}")

    def test_script_level_errors(self):
        from script_model.wire.actions import dimension_states
        deck = card_with(8, _step(duel("SendtoDeck", name("g"), name("tp"),
                                       const("SEQ_DECKTOP"),
                                       const("REASON_EFFECT"))))
        drow = next(r for r in prep(deck)
                    if r["atom_type"] == "SEND_TO_DECK")
        with self.assertRaises(ValueError):  # 方法与族不符（跨族 site）
            dimension_states(deck, drow["site"], "BANISH")
        rem = card_with(9, _step(duel("Remove", name("g"),
                                      const("POS_FACEUP"),
                                      const("REASON_EFFECT"))))
        rrow = next(r for r in prep(rem) if r["atom_type"] == "BANISH")
        import script_model.wire.actions as A
        real = A.resolve
        broken = {"node": "ConstRef"}  # 缺有效 name
        with patch_resolve(real, lambda doc, p: broken if p == rrow["site"]
                           else real(doc, p)):
            with self.assertRaises(ValueError):
                dimension_states(rem, rrow["site"], "BANISH")


def patch_resolve(real, fake):
    import unittest.mock as mock
    import script_model.wire.actions as A
    return mock.patch.object(A, "resolve", fake)


class NoDimFamilies(unittest.TestCase):
    def test_eight_families_applicable_false(self):
        from script_model.wire.actions_run import run_actions  # noqa: F401
        steps = [_step(duel("Destroy", name("g"))),
                 _step(duel("Draw", name("tp"), lit(1))),
                 _step(duel("Damage", name("tp"), lit(500), lit(0))),
                 _step(duel("Recover", name("tp"), lit(500), lit(0))),
                 _step(duel("SendtoGrave", name("g"), lit(0))),
                 _step(duel("SendtoHand", name("g"), lit(0))),
                 _step(duel("SpecialSummonComplete"))]
        s = card_with(9, *steps)
        rows = prep(s)
        types = {r["atom_type"] for r in rows}
        self.assertTrue({"DESTROY", "DRAW", "LP_DAMAGE", "LP_RECOVER",
                         "SEND_TO_GY", "SEND_TO_HAND",
                         "SPECIAL_SUMMON_COMPLETE"} <= types)
        from script_model.wire.actions import DIMENSIONS
        for r in rows:
            self.assertNotIn(r["atom_type"], DIMENSIONS)


if __name__ == "__main__":
    unittest.main()
