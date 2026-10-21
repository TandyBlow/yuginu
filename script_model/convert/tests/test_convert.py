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

    def test_clone_chain_stores_source_and_only_incremental_attrs(self):
        cs = conv(script(
            "local e1=Effect.CreateEffect(c)\n"
            "e1:SetType(EFFECT_TYPE_SINGLE)\n"
            "e1:SetOperation(c123456.op)\n"
            "local e2=e1:Clone()\n"
            "e2:SetCode(EVENT_SUMMON_SUCCESS)\n"
            "local e3=Effect.Clone(e2)\n"
            "c:RegisterEffect(e2)\n"
            "Duel.RegisterEffect(e3,0)\n"))
        self.assertEqual(cs.status, "complete")
        self.assertEqual([e.origin for e in cs.effects],
                         ["create", "clone", "clone"])
        self.assertEqual([to_dict(e.clone_of) for e in cs.effects[1:]],
                         [{"node": "Name", "id": "e1"},
                          {"node": "Name", "id": "e2"}])
        self.assertEqual([a.set for a in cs.effects[1].attrs], ["SetCode"])
        self.assertEqual(cs.effects[2].attrs, [])
        self.assertEqual(cs.effects[1].handlers, {})
        self.assertEqual([len(e.register or []) for e in cs.effects], [0, 1, 1])

    def test_assign_creator_writes_existing_binding_across_block(self):
        for call, origin in (("Effect.CreateEffect(c)", "create"),
                             ("Effect.GlobalEffect()", "global_effect"),
                             ("source:Clone()", "clone"),
                             ("Effect.Clone(source)", "clone")):
            with self.subTest(call=call):
                cs = conv(script(
                    "local source=Effect.CreateEffect(c)\n"
                    "local e\n"
                    f"do e={call} end\n"
                    "e:SetLabel(7)\n"
                    "c:RegisterEffect(e)\n"))
                self.assertEqual(cs.status, "complete")
                self.assertEqual(cs.effects[1].origin, origin)
                self.assertEqual([a.set for a in cs.effects[1].attrs],
                                 ["SetLabel"])
                self.assertEqual(len(cs.effects[1].register), 1)

    def test_assign_creator_without_local_and_rebinding(self):
        cs = conv(script(
            "do e=Effect.CreateEffect(c) end\n"
            "c:RegisterEffect(e)\n"
            "do e=e:Clone() end\n"
            "c:RegisterEffect(e)\n"))
        self.assertEqual(cs.status, "complete")
        self.assertEqual([e.node_id for e in cs.effects], ["e", "e#2"])
        self.assertEqual([len(e.register) for e in cs.effects], [1, 1])

    def test_clone_source_sensitive_alias_shadow_and_assign(self):
        cs = conv(script(
            "local e=Effect.CreateEffect(c)\n"
            "local alias=e\n"
            "local copy=alias:Clone()\n"
            "do\n"
            "local e=Group.CreateGroup()\n"
            "local g=e:Clone()\n"
            "local h=Effect.Clone(e)\n"
            "end\n"
            "e=Group.CreateGroup()\n"
            "local g=e:Clone()\n"
            "local unknown=missing:Clone()\n"
            "c:RegisterEffect(unknown)\n"
            "c:RegisterEffect(make_effect())\n"))
        self.assertEqual([e.origin for e in cs.effects[:2]], ["create", "clone"])
        self.assertEqual(len(cs.effects), 4)
        self.assertEqual([e.unexplained.code for e in cs.effects[2:]],
                         ["unresolved_register", "unresolved_register"])
