# -*- coding: utf-8 -*-
"""test_convert — 转换器装配行为回归（格式层 29 例不覆盖的语义）：块遍历、
作用域与遮蔽、别名、创建注册表、注册归属与未解析合成、GlobalEffect origin。
运行：python -m unittest discover -s script_model/convert/tests -t ."""
import unittest

from script_model.convert.script import convert_source
from script_model.format.base import to_dict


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

    def test_alias_register_and_setlabel(self):
        cs = conv(script(
            "\tlocal e1=Effect.CreateEffect(c)\n"
            "\tlocal registered=e1\n"
            "\tregistered:SetLabel(5)\n"
            "\tc:RegisterEffect(registered)\n"))
        self.assertEqual([e.node_id for e in cs.effects], ["e1"])
        self.assertTrue(cs.effects[0].labels)
        self.assertEqual([r.span for r in cs.effects[0].register], [5])

    def test_unresolved_register_synthetic(self):
        cs = conv(script(
            "\tlocal e1=Effect.CreateEffect(c)\n"
            "\tdo\n"
            "\t\tlocal e1=c\n"
            "\t\tc:RegisterEffect(e1)\n"
            "\tend\n"
            "\tc:RegisterEffect(get_e())\n"))
        ids = [e.node_id for e in cs.effects]
        self.assertEqual(ids[0], "e1")
        self.assertEqual([i for i in ids if i.startswith("reg@")],
                         ["reg@5", "reg@7"])
        self.assertEqual(cs.unexplained_ids, ["reg@5", "reg@7"])
        self.assertEqual(cs.status, "partial")
        self.assertFalse(cs.effects[0].register)
        for e in cs.effects[1:]:
            self.assertEqual(e.unexplained.code, "unresolved_register")

    def test_unresolved_register_entry_metadata(self):
        cs = conv(script(
            "\tlocal e=c\n"
            "\tc:RegisterEffect(e)\n"
            "\ttc:RegisterEffect(e)\n"
            "\tDuel.RegisterEffect(e, 0)\n"))
        regs = [e.register[0] for e in cs.effects]
        self.assertEqual([r.via for r in regs],
                         ["c:RegisterEffect", "tc:RegisterEffect",
                          "Duel.RegisterEffect"])
        self.assertEqual([to_dict(r.target) for r in regs[1:]],
                         [{"node": "Name", "id": "tc"},
                          {"node": "Lit", "value": 0}])

    def test_aux_filter_not_creator(self):
        cs = conv(script("\tlocal filter=aux.NecroValleyFilter(c)\n"))
        self.assertEqual(cs.effects, [])
        self.assertEqual(cs.status, "complete")

    def test_closure_factory_not_creator(self):
        cs = conv(script("\tlocal op=aux.UnionEquipOperation(s.filter)\n"))
        self.assertEqual(cs.effects, [])
        self.assertEqual(cs.status, "complete")

    def test_lib_creator_registered_partial(self):
        cs = conv(script("\tlocal e1=aux.AddRitualProcGreater2(c)\n"))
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

    def test_global_effect_origin(self):
        cs = conv(script(
            "\tlocal g=Effect.GlobalEffect()\n"
            "\tc:RegisterEffect(g)\n"))
        self.assertEqual(cs.effects[0].origin, "global_effect")

    def test_bitwise_floordiv_and_bnot(self):
        cs = conv(script(
            "\tlocal x=a&b|c~d<<e>>f\n"
            "\tlocal y=g//h\n"
            "\tlocal z=~i\n"))
        ops, unops = set(), set()

        def walk(v):
            if isinstance(v, dict):
                if v.get("node") == "BinOp":
                    ops.add(v["op"])
                elif v.get("node") == "UnOp":
                    unops.add(v["op"])
                for c in v.values():
                    walk(c)
            elif isinstance(v, list):
                for c in v:
                    walk(c)

        walk(to_dict(cs))
        self.assertEqual(ops, {"&", "|", "~", "<<", ">>", "//"})
        self.assertEqual(unops, {"~"})
