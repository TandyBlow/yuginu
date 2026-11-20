"""L2–L10：读取同版真库与卡 JSON，核对参数、闭包和独立副作用。"""
import unittest

from .test_l import _conn, _registry, _real_db
from script_model.consume.runner import consume_card
from script_model.consume.operations import number
from script_model.consume.values import FunctionValue


@unittest.skipUnless(_real_db(), "真库不在本机")
class TestProfiles(unittest.TestCase):
    def setUp(self):
        self.conn = _conn()
        self.addCleanup(self.conn.close)
        self.reg = _registry(self.conn)

    def card(self, cid, node):
        run = consume_card(self.conn, self.reg, f"script/c{cid}.lua")
        self.assertTrue(run["unchanged"])
        it = run["interp"]
        self.assertIsNone(it.halted)
        inst = next(i for i in it.instances if i.id == it.claimed[node]["effect"])
        return it, inst

    def test_l2_equal_level_grave_and_extraop(self):
        it, e = self.card(12157563, "e1")
        op = e.handler_map()["operation"]
        self.assertIsInstance(op, FunctionValue)
        self.assertEqual(op.capture.get("level_function").name, "Card.GetLevel")
        self.assertEqual(op.capture.get("greater_or_equal"), "Equal")
        self.assertEqual(op.capture.get("summon_location").name, "LOCATION_GRAVE")
        self.assertEqual(op.capture.get("extra_operation").name, "s.extraop")
        self.assertEqual([r["span"] for r in e.registrations], [1756, 9])
        self.assertFalse(any(ev["fn"] == "s.extraop" for ev in it.events))
        self.assertEqual(e.effective("SetCountLimit"), 12157563)
        self.assertEqual(e.effective("SetDescription"), 12157563 * 16)

    def test_l3_greater_pause_preserves_card_registration(self):
        it, e = self.card(60921537, "e1")
        op = e.handler_map()["operation"].capture
        self.assertEqual(op.get("greater_or_equal"), "Greater")
        self.assertEqual(op.get("summon_location"), 0x12)
        self.assertEqual(op.get("grave_filter").name, "c60921537.grfilter")
        self.assertEqual(op.get("extra_operation").name, "c60921537.extraop")
        self.assertEqual([r["span"] for r in e.registrations], [6])

    def test_l4_equalcode_original_level_and_deferred_codelist(self):
        it, e = self.card(23160024, "e5")
        op = e.handler_map()["operation"].capture
        self.assertEqual(op.get("level_function").name, "Card.GetOriginalLevel")
        filt = op.get("filter").capture
        self.assertEqual(filt.get("f").name, "Card.IsCode")
        self.assertEqual(filt.get("ext_params").array, [98287529])
        deferred = [ev for ev in it.events if ev["kind"] == "side_effect_pending"]
        self.assertEqual(deferred[0]["helper"], "AddCodeList")
        self.assertEqual(deferred[0]["args"][1:], [98287529])
        self.assertEqual(deferred[0]["definition"]["span"], 533)

    def test_l5_two_codes_survive_varargs_and_filter_invocation(self):
        it, e = self.card(95612049, "e1")
        op = e.handler_map()["operation"].capture
        self.assertEqual(op.get("summon_location"), 3)
        self.assertEqual(op.get("mat_filter").name, "c95612049.mfilter")
        filt = op.get("filter")
        self.assertEqual(filt.capture.get("ext_params").array, [46427957, 72426662])
        from script_model.consume.values import CardRef
        it._call(filt, [CardRef(123)], it.site(None))
        event = [ev for ev in it.events if ev["kind"] == "runtime_pending"][-1]
        self.assertEqual(event["value"]["context"]["args"],
                         [{"$card": 123}, 46427957, 72426662])

    def test_l6_ursarctic_refs_never_entered(self):
        it, e = self.card(28715905, "e1")
        self.assertEqual(e.effective("SetRange").name, "LOCATION_HAND")
        for role in ("condition", "cost", "target", "operation"):
            ref = e.handler_map()[role]
            self.assertEqual(ref.key, "Auxiliary.UrsarcticSpSummon" + role.title())
            self.assertNotIn(ref.key, {ev["fn"] for ev in it.events})

    def test_l7_drytron_capture_and_activity_counter(self):
        it, e = self.card(22420202, "e2")
        self.assertEqual(e.handler_map()["operation"].capture.get("func").name,
                         "c22420202.extraop")
        activity = [ev for ev in it.events if ev["kind"] == "runtime_pending"
                    and ev["value"]["note"] == "engine_call:Duel.AddCustomActivityCounter"]
        self.assertEqual(len(activity), 1)
        self.assertEqual(activity[0]["value"]["context"]["args"][0], 97148796)
        self.assertEqual(activity[0]["value"]["context"]["args"][2]["key"],
                         "Auxiliary.DrytronCounterFilter")

    def test_l8_neos_two_returns_and_clone_slots(self):
        it, e1 = self.card(49352945, "e3")
        e2 = next(i for i in it.instances if i.parent is e1)
        self.assertEqual(number(e1.effective("SetType")), 0x202)
        self.assertEqual(number(e2.effective("SetType")), 0x82)
        self.assertEqual(e2.snapshot["SetType"], [0x202])
        self.assertEqual(e1.handler_map()["condition"].key, "Auxiliary.NeosReturnConditionForced")
        self.assertEqual(e2.handler_map()["condition"].key, "Auxiliary.NeosReturnConditionOptional")
        ret = next(ev for ev in it.events if ev["kind"] == "helper_return"
                   and ev["helper"] == "EnableNeosReturn")
        self.assertEqual(ret["values"], [{"$effect": e1.id}, {"$effect": e2.id}])
        self.assertEqual(len(e1.registrations), 1)
        self.assertEqual(len(e2.registrations), 1)

    def test_l9_link_explicit_max_skips_getlink(self):
        it, e = self.card(35871958, "e0")
        for role in ("condition", "target", "operation"):
            capture = e.handler_map()[role].capture
            self.assertEqual(capture.get("minct"), 1)
            self.assertEqual(capture.get("maxct"), 1)
            self.assertIsNone(capture.get("gf"))
        self.assertFalse(any(ev["kind"] == "runtime_pending" and
                             "GetLink" in ev["value"]["note"] for ev in it.events))

    def test_l10_equip_default_target_and_second_effect(self):
        it, e1 = self.card(43150717, "e1")
        self.assertIn("target", e1.handler_map())
        capture = e1.handler_map()["target"].capture
        self.assertIsNone(capture.get("eqlimit"))
        self.assertEqual(capture.get("loc1").name, "LOCATION_MZONE")
        e2 = next(i for i in it.instances if getattr(i.effective("SetCode"),
                                                   "name", None) == "EFFECT_EQUIP_LIMIT")
        self.assertEqual(e2.effective("SetValue"), 1)
        self.assertEqual([r["span"] for r in e2.registrations], [1857])
        self.assertIn(1849, [r["span"] for r in e1.registrations])
