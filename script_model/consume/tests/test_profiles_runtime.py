"""L11/L12 显式调用真实 creation；L15 真库闭包跨调用隔离。"""
import json
import unittest

from . import fx
from .test_l import _conn, _registry, _real_db
from script_model.consume import Interp
from script_model.consume.evalexpr import Env
from script_model.consume.operations import number
from script_model.consume.values import CardRef, PendingValue


@unittest.skipUnless(_real_db(), "真库不在本机")
class TestRuntimeProfiles(unittest.TestCase):
    def setUp(self):
        self.conn = _conn()
        self.addCleanup(self.conn.close)
        self.reg = _registry(self.conn)

    def creation(self, cid, nid):
        d = json.loads(self.conn.execute("select json from v2_script where path=?",
                       (f"script/c{cid}.lua",)).fetchone()[0])
        it = Interp(d, self.reg).run()
        self.assertNotIn(nid, it.claimed)
        rec = next(e for e in d["effects"] if e["node_id"] == nid)
        it.fn_key = next(k for k in it.functions if k.endswith("." + nid.split("@")[1]))
        env = Env(parent=it.script_env)
        env.declare("c", CardRef(cid))
        env.declare("tc", PendingValue(fx.name("selected_card"), it.site(rec["span"])))
        result = it._eval_call(rec["creation"], env, it.site(rec["span"]))
        return it, result[0]

    def test_l11_originalcode_preserves_runtime_value_and_reset(self):
        it, e = self.creation(30312361, "e1@operation")
        self.assertIsNone(it.halted)
        self.assertEqual(e.effective("SetCode").name, "EFFECT_CHANGE_CODE")
        self.assertIsInstance(e.effective("SetValue"), PendingValue)
        self.assertEqual(e.effective("SetValue").note, "invoke_opaque")
        self.assertEqual(e.effective("SetValue").expr["method"], "GetOriginalCodeRule")
        self.assertEqual(number(e.effective("SetReset")),
                         sum(self.reg.constant(k) for k in
                             ("RESET_EVENT", "RESETS_STANDARD", "RESET_PHASE", "PHASE_END")))
        self.assertTrue(e.registrations)
        call = next(ev for ev in it.events if ev["kind"] == "helper_call"
                    and ev["helper"] == "BecomeOriginalCode")
        self.assertEqual(call["fn"], "c30312361.operation")

    def test_l12_explicit_range_retains_preceding_type_read(self):
        it, e = self.creation(58153103, "e1@regop")
        self.assertIsNone(it.halted)
        self.assertEqual(e.effective("SetValue"), 59464593)
        self.assertEqual(e.effective("SetRange").name, "LOCATION_MZONE")
        self.assertEqual(e.handler_map()["condition"].name, "c58153103.condition")
        reads = [ev for ev in it.events if ev["kind"] == "runtime_pending"]
        self.assertTrue(any(ev["value"]["note"] == "card_method:GetOriginalType" for ev in reads))
        deferred = [ev for ev in it.events if ev["kind"] == "side_effect_pending"]
        self.assertEqual(deferred[-1]["args"][1], 59464593)
        self.assertEqual(deferred[-1]["fn"], "Auxiliary.EnableChangeCode")

    def test_l15_real_helper_two_calls_keep_filter_and_extraop(self):
        def ritual(f, op):
            return fx.call(fx.field(fx.name("aux"), "AddRitualProcEqual2"),
                           fx.name("c"), fx.field(fx.name("s"), f), fx.lit(None),
                           fx.lit(None), fx.lit(None), fx.lit(False),
                           fx.field(fx.name("s"), op))
        d = fx.script(10000042, {
            "s.initial_effect": fx.init_fn(fx.local_(["e1"], [ritual("f1", "op1")]),
                                           fx.local_(["e2"], [ritual("f2", "op2")])),
            **{f"s.{k}": fx.fndef([]) for k in ("f1", "f2", "op1", "op2")}}, [])
        it = Interp(d, self.reg).run()
        self.assertIsNone(it.halted)
        self.assertEqual(len(it.instances), 2)
        for e, f, op in zip(it.instances, ("f1", "f2"), ("op1", "op2")):
            capture = e.handler_map()["operation"].capture
            self.assertEqual(capture.get("filter").name, f"s.{f}")
            self.assertEqual(capture.get("extra_operation").name, f"s.{op}")
            self.assertEqual(capture.get("summon_location").name, "LOCATION_HAND")
        self.assertIsNot(it.instances[0].handler_map()["operation"].capture,
                         it.instances[1].handler_map()["operation"].capture)
