# -*- coding: utf-8 -*-
"""test_convert — 转换器装配行为回归（格式层 29 例不覆盖的语义）：块遍历、
作用域与遮蔽、创建注册表、注册归属、GlobalEffect origin、regold 配对。
运行：python -m unittest discover -s script_model/convert/tests -t ."""
import unittest

from script_model.convert.regold import _CONFLICTS, _merge
from script_model.convert.script import convert_source


def conv(lua, card=123456):
    """.lua 文本 → CardScript（夹具：固定路径与假哈希）。"""
    return convert_source(lua, path=f"script/c{card}.lua", sha256="0" * 64,
                          zip_sha256="1" * 64, card_id=card, kind="card")


def script(body):
    return f"function c123456.initial_effect(c)\n{body}end\n"


class AssembleTest(unittest.TestCase):
    def test_elseif_creator_modeled(self):
        cs = conv(script(
            "\tlocal e1=Effect.CreateEffect(c)\n"
            "\tif c:IsCode(0) then\n"
            "\t\te1:SetType(EFFECT_TYPE_SINGLE)\n"
            "\telseif c:IsCode(1) then\n"
            "\t\tlocal e2=Effect.CreateEffect(c)\n"
            "\t\te2:SetType(EFFECT_TYPE_FIELD)\n"
            "\telse\n"
            "\t\tlocal e3=Effect.CreateEffect(c)\n"
            "\t\te3:SetType(EFFECT_TYPE_TRIGGER_F)\n"
            "\tend\n"))
        self.assertEqual([e.node_id for e in cs.effects],
                         ["e1", "e2", "e3"])
        self.assertEqual([a.set for a in cs.effects[1].attrs], ["SetType"])
        self.assertEqual([a.set for a in cs.effects[2].attrs], ["SetType"])

    def test_fornum_repeat_creators_and_slot(self):
        cs = conv(
            "function c123456.initial_effect(c)\n"
            "\tlocal e1=Effect.CreateEffect(c)\n"
            "\tc:RegisterEffect(e1)\n"
            "end\n"
            "function c123456.op(c)\n"
            "\tfor i=1,3 do\n"
            "\t\tlocal e2=Effect.CreateEffect(c)\n"
            "\t\taux.GCheckAdditional=c\n"
            "\t\tc:RegisterEffect(e2)\n"
            "\tend\n"
            "\trepeat\n"
            "\t\tlocal e3=Effect.CreateEffect(c)\n"
            "\tuntil true\n"
            "end\n")
        self.assertEqual([e.node_id for e in cs.effects],
                         ["e1", "e2@op", "e3@op"])
        self.assertEqual(cs.shared_slots[0]["name"], "aux.GCheckAdditional")
        self.assertEqual(cs.shared_slots[0]["writers"], ["c123456.op@8"])

    def test_scope_shadowing_disambiguated(self):
        cs = conv(script(
            "\tlocal e1=Effect.CreateEffect(c)\n"
            "\tdo\n"
            "\t\tlocal e1=Effect.CreateEffect(c)\n"
            "\t\te1:SetType(EFFECT_TYPE_SINGLE)\n"
            "\tend\n"
            "\te1:SetRange(LOCATION_MZONE)\n"))
        self.assertEqual([e.node_id for e in cs.effects], ["e1", "e1#2"])
        self.assertEqual([a.set for a in cs.effects[0].attrs], ["SetRange"])
        self.assertEqual([a.set for a in cs.effects[1].attrs], ["SetType"])

    def test_aux_filter_not_creator(self):
        cs = conv(script(
            "\tlocal filter=aux.NecroValleyFilter(c)\n"))
        self.assertEqual(cs.effects, [])
        self.assertEqual(cs.status, "complete")

    def test_closure_factory_not_creator(self):
        cs = conv(script(
            "\tlocal op=aux.UnionEquipOperation(s.filter)\n"))
        self.assertEqual(cs.effects, [])
        self.assertEqual(cs.status, "complete")

    def test_shadowing_by_plain_local(self):
        cs = conv(script(
            "\tlocal e1=Effect.CreateEffect(c)\n"
            "\tdo\n"
            "\t\tlocal e1=c\n"
            "\t\te1:SetType(EFFECT_TYPE_SINGLE)\n"
            "\tend\n"
            "\te1:SetRange(LOCATION_MZONE)\n"))
        self.assertEqual([e.node_id for e in cs.effects], ["e1"])
        self.assertEqual([a.set for a in cs.effects[0].attrs], ["SetRange"])

    def test_shadowing_by_loop_var(self):
        cs = conv(script(
            "\tlocal e1=Effect.CreateEffect(c)\n"
            "\tfor e1 in pairs(t) do\n"
            "\t\te1:SetType(EFFECT_TYPE_SINGLE)\n"
            "\tend\n"
            "\te1:SetRange(LOCATION_MZONE)\n"))
        self.assertEqual([a.set for a in cs.effects[0].attrs], ["SetRange"])

    def test_register_unresolved_dropped(self):
        cs = conv(script(
            "\tlocal e1=Effect.CreateEffect(c)\n"
            "\tdo\n"
            "\t\tlocal e2=Effect.CreateEffect(c)\n"
            "\t\tlocal tc=c\n"
            "\t\ttc:RegisterEffect(e2)\n"
            "\tend\n"
            "\tc:RegisterEffect(ext_eff)\n"
            "\tc:RegisterEffect(get_e())\n"))
        self.assertEqual([e.node_id for e in cs.effects], ["e1", "e2"])
        self.assertFalse(cs.effects[0].register)
        self.assertEqual([r.span for r in cs.effects[1].register], [6])

    def test_global_effect_origin(self):
        cs = conv(script(
            "\tlocal g=Effect.GlobalEffect()\n"
            "\tc:RegisterEffect(g)\n"))
        self.assertEqual(cs.effects[0].origin, "global_effect")

    def test_lib_creator_registered_partial(self):
        cs = conv(script(
            "\tlocal e1=aux.AddRitualProcGreater2(c)\n"))
        self.assertEqual([e.node_id for e in cs.effects], ["e1"])
        self.assertEqual(cs.status, "partial")
        self.assertEqual(cs.unexplained_ids, ["e1"])
        self.assertEqual(cs.effects[0].unexplained.code, "lib_created_effect")

    def test_register_attribution_by_argument(self):
        cs = conv(script(
            "\tlocal e1=Effect.CreateEffect(c)\n"
            "\tlocal e2=Effect.CreateEffect(c)\n"
            "\te1:SetType(EFFECT_TYPE_IGNITION)\n"
            "\te2:SetType(EFFECT_TYPE_FIELD)\n"
            "\tc:RegisterEffect(e1)\n"
            "\tc:RegisterEffect(e2)\n"))
        self.assertEqual([r.span for r in cs.effects[0].register], [6])
        self.assertEqual([r.span for r in cs.effects[1].register], [7])


class MergeTest(unittest.TestCase):
    def setUp(self):
        _CONFLICTS.clear()

    def test_insert_before_keeps_rt_det_position(self):
        hand = {"node": "Block",
                "body": [{"node": "CallStep", "span": 6, "rt_det": True}]}
        auto = {"node": "Block",
                "body": [{"node": "CallStep", "span": 5},
                         {"node": "CallStep", "span": 6}]}
        merged = _merge(auto, hand)
        self.assertNotIn("rt_det", merged["body"][0])
        self.assertIs(merged["body"][1]["rt_det"], True)
        self.assertEqual(_CONFLICTS, [])

    def test_unpairable_list_reports_conflict(self):
        hand = {"node": "X", "items": [{"a": 1, "rt_det": True}]}
        auto = {"node": "X", "items": [{"a": 2}, {"a": 3}]}
        merged = _merge(auto, hand)
        self.assertNotIn("rt_det", merged["items"][0])
        self.assertTrue(any("无可配对" in c for c in _CONFLICTS))

    def test_same_sig_ambiguity_reported(self):
        hand = {"node": "Block",
                "body": [{"node": "CallStep", "span": 6, "rt_det": True}]}
        auto = {"node": "Block",
                "body": [{"node": "CallStep", "span": 6},
                         {"node": "CallStep", "span": 6}]}
        merged = _merge(auto, hand)
        self.assertNotIn("rt_det", merged["body"][0])
        self.assertNotIn("rt_det", merged["body"][1])
        self.assertTrue(any("同签名数目不等" in c for c in _CONFLICTS))

    def test_spanless_reorder_reported(self):
        hand = {"node": "X",
                "branches": [{"node": "Branch", "n": 1, "rt_det": True},
                             {"node": "Branch", "n": 2}]}
        auto = {"node": "X",
                "branches": [{"node": "Branch", "n": 2},
                             {"node": "Branch", "n": 1}]}
        merged = _merge(auto, hand)
        self.assertNotIn("rt_det", merged["branches"][1])
        self.assertTrue(any("内容不一致" in c for c in _CONFLICTS))

    def test_keyed_deletion_loss_reported(self):
        hand = {"node": "CardScript",
                "effects": [{"node": "EffectRecord", "node_id": "e1",
                             "rt_det": True},
                            {"node": "EffectRecord", "node_id": "e2",
                             "unexplained": {"node": "Unexplained",
                                             "code": "x"}}]}
        auto = {"node": "CardScript",
                "effects": [{"node": "EffectRecord", "node_id": "e1"}]}
        merged = _merge(auto, hand)
        self.assertIs(merged["effects"][0]["rt_det"], True)
        self.assertTrue(any("e2" in c for c in _CONFLICTS))
