"""live 适配的上下文隔离、副作用和缺值降级。"""
import unittest

from .test_native import AVAILABLE
from script_model.engine.adapter import Unavailable
from script_model.engine.corpus import Corpus
from script_model.engine.session import Session
from script_model.engine.adapter import Adapter
from script_model.engine.runtime_report import runtime_report
from script_model.consume.helpers import LibRegistry
from script_model.consume.interp import Interp
from script_model.consume.evalexpr import Env
from script_model.consume.tests import fx


@unittest.skipUnless(AVAILABLE, "同版 Windows 引擎不在本机")
class TestAdapter(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.corpus = Corpus()

    @classmethod
    def tearDownClass(cls):
        cls.corpus.close()

    def test_runtime_same_node_gets_changed_real_state(self):
        session = Session(self.corpus, 2139640)
        try:
            adapter = Adapter(session)
            registry = LibRegistry(self.corpus.document, self.corpus.baseline["libs_sha256"])
            it = Interp(self.corpus.document("script/c2139640.lua"), registry, adapter=adapter).run()
            call = fx.call(fx.field(fx.name("Duel"), "GetLP"), fx.lit(0))
            env = Env(parent=it.globals)
            session.eval("Duel.SetLP(0,7100)")
            first = it._eval_call(call, env, it.site(None))
            session.eval("Duel.SetLP(0,7200)")
            second = it._eval_call(call, env, it.site(None))
            self.assertEqual(first, [7100])
            self.assertEqual(second, [7200])
        finally:
            session.close()

    def test_all_listed_requests_consumed_without_hiding_other_pending(self):
        result = runtime_report(self.corpus)
        self.assertEqual(result["resolved_total"], 48)
        self.assertTrue(result["requests_passed"])
        self.assertTrue(result["input_unchanged"])
        self.assertEqual(result["runtime_requests_pending"], 0)
        self.assertEqual(result["counts"], {"executed_structural": 74, "handler_scope": 2})
        self.assertEqual(result["native_actions_pending"], 0)
        self.assertEqual(result["failures_unexpected"], [])
        self.assertEqual(result["failures_missing"], [])
        other = next(r for r in result["rows"] if r["path"] == "script/c72705654.lua")
        self.assertEqual(other["native_actions_pending"], [])

    def test_duel_register_intercepts_pending_effect(self):
        # 缺口1负例：native_pending 效果经卡侧或 Duel 注册都不得直呼原生
        session = Session(self.corpus, 2139640)
        try:
            adapter = Adapter(session)
            reg = LibRegistry(self.corpus.document,
                              self.corpus.baseline["libs_sha256"])
            pending_set = {"node": "CallStep", "span": 7,
                           "expr": fx.invoke(fx.name("e1"), "SetLabel",
                                             fx.call(fx.field(fx.name("Duel"),
                                                        "GetFieldGroup"),
                                                     fx.lit(0)))}
            d = fx.script(2139640, {"s.initial_effect": fx.init_fn(
                fx.local_(["e1"], [fx.create()]),
                pending_set,
                fx.callstep(fx.invoke(fx.name("c"), "RegisterEffect",
                                      fx.name("e1"))),
                fx.callstep(fx.call(fx.field(fx.name("Duel"),
                                             "RegisterEffect"),
                                    fx.name("e1"), fx.lit(0))),
            )}, [])
            pre = session.observations()
            it = Interp(d, reg, adapter=adapter).run()
            e1 = fx.instance_by_var(it, "e1")
            self.assertTrue(getattr(e1, "native_pending", False))
            pend = [e for e in it.events
                    if e["kind"] == "native_register_pending"]
            self.assertEqual(len(pend), 2)   # 两种形态都拦截并留诊断
            names = [o["name"] for o in session.observations()[len(pre):]]
            self.assertNotIn("Card.RegisterEffect", names)
            self.assertNotIn("Duel.RegisterEffect", names)
            self.assertEqual(adapter.failures[0]["site"]["span"], 7)
        finally:
            session.close()

    def test_register_effect_forced_flag_reaches_native(self):
        # 缺口2负例：RegisterEffect 实参整体透传；待求值实参拦截不静默
        session = Session(self.corpus, 2139640)
        try:
            adapter = Adapter(session)
            reg = LibRegistry(self.corpus.document,
                              self.corpus.baseline["libs_sha256"])
            forced = {"node": "CallStep", "span": 8,
                      "expr": fx.invoke(fx.name("c"), "RegisterEffect",
                                        fx.name("e1"), fx.lit(True))}
            opaque = {"node": "CallStep", "span": 9,
                      "expr": fx.invoke(fx.name("c"), "RegisterEffect",
                                        fx.name("e2"),
                                        fx.call(fx.field(fx.name("Duel"),
                                                   "GetFieldGroup"),
                                                fx.lit(0)))}
            d = fx.script(2139640, {"s.initial_effect": fx.init_fn(
                fx.local_(["e1"], [fx.create()]), forced,
                fx.local_(["e2"], [fx.create()]), opaque,
            )}, [])
            pre = session.observations()
            it = Interp(d, reg, adapter=adapter).run()
            regs = [o for o in session.observations()[len(pre):]
                    if o["name"] == "Card.RegisterEffect"]
            self.assertEqual(len(regs), 1)      # 只落地 forced 那次
            # observer 编码：args = [接收者, 实参...]；第二实参 true 到达原生
            self.assertEqual(len(regs[0]["args"]), 3)
            self.assertIs(regs[0]["args"][2], True)
            pend = [e for e in it.events
                    if e["kind"] == "native_register_pending"]
            self.assertEqual(len(pend), 1)      # 待求值实参：拦截留账
            self.assertEqual(adapter.failures[-1]["note"],
                             "RegisterEffect")
        finally:
            session.close()

    def test_c72705654_merged_delayed_event_lands(self):
        # 收口验收：helper 整调用原生执行并回填 custom_code，
        # SetCode@33 与注册@41 实际落地原生；跨会话确定性
        reg = LibRegistry(self.corpus.document,
                          self.corpus.baseline["libs_sha256"])
        codes = []
        for _ in range(2):
            session = Session(self.corpus, 72705654)
            try:
                adapter = Adapter(session)
                pre = session.observations()
                it = Interp(self.corpus.document("script/c72705654.lua"),
                            reg, adapter=adapter).run()
                self.assertIsNone(it.halted)
                kinds = ("runtime_pending", "side_effect_pending",
                         "helper_pending", "native_action_pending",
                         "native_register_pending")
                self.assertEqual(
                    [e for e in it.events if e["kind"] in kinds], [])
                self.assertEqual(adapter.failures, [])
                self.assertIn("helper:RegisterMergedDelayedEvent_ToSingleCard",
                              [r["note"] for r in adapter.resolved])
                e3 = next(i for i in it.instances if i.site.var == "e3")
                code = e3.effective("SetCode")
                self.assertIsInstance(code, int)
                obs = session.observations()[len(pre):]
                sets = [o for o in obs if o["name"] == "Effect.SetCode"
                        and o["args"][0].get("ref") == e3.native_id]
                self.assertEqual(len(sets), 1)
                self.assertEqual(sets[0]["args"][1], code)  # 落地原生
                regs = [o for o in obs if o["name"] == "Card.RegisterEffect"
                        and o["args"][0].get("ref") == session.card["ref"]]
                self.assertGreaterEqual(len(regs), 3)  # e0/e1/e2/e3 卡侧注册
                # 精确锁：e3 的注册必须按接收卡+实例身份落地一次
                regs_e3 = [o for o in regs
                           if o["args"][1].get("ref") == e3.native_id]
                self.assertEqual(len(regs_e3), 1)
                codes.append(code)
            finally:
                session.close()
        self.assertEqual(codes[0], codes[1])  # fresh duel 下确定性

    def test_deferred_helper_failure_keeps_interception(self):
        # P2 负例：helper 失败后返回待求值而非确定 nil——
        # SetCode 与注册继续被拦截，不向引擎提交 SetCode(nil)
        session = Session(self.corpus, 72705654)
        try:
            adapter = Adapter(session)
            reg = LibRegistry(self.corpus.document,
                              self.corpus.baseline["libs_sha256"])
            orig_eval = session.eval

            def failing_eval(body):
                if "RegisterMergedDelayedEvent_ToSingleCard" in body:
                    raise Unavailable("injected")
                return orig_eval(body)

            session.eval = failing_eval
            pre = session.observations()
            it = Interp(self.corpus.document("script/c72705654.lua"),
                        reg, adapter=adapter).run()
            self.assertIsNone(it.halted)
            self.assertIn("helper:RegisterMergedDelayedEvent_ToSingleCard",
                          [f["note"] for f in adapter.failures])
            e3 = next(i for i in it.instances if i.site.var == "e3")
            self.assertTrue(getattr(e3, "native_pending", False))
            kinds = [e["kind"] for e in it.events]
            self.assertIn("native_action_pending", kinds)
            self.assertIn("native_register_pending", kinds)
            from script_model.consume.values import PendingValue
            self.assertIsInstance(e3.effective("SetCode"), PendingValue)
            obs = session.observations()[len(pre):]
            self.assertFalse(  # SetCode(nil) 未落原生
                any(o["name"] == "Effect.SetCode"
                    and o["args"][0].get("ref") == e3.native_id for o in obs))
            self.assertFalse(  # e3 注册未落原生
                any(o["name"] == "Card.RegisterEffect"
                    and o["args"][1].get("ref") == e3.native_id for o in obs))
        finally:
            session.close()

    def test_codelist_written_by_engine_not_assumed(self):
        session = Session(self.corpus, 49721684)
        try:
            adapter = Adapter(session)
            reg = LibRegistry(self.corpus.document, self.corpus.baseline["libs_sha256"])
            it = Interp(self.corpus.document("script/c49721684.lua"), reg, adapter=adapter).run()
            self.assertIsNone(it.halted)
            ref = session.card["ref"]
            result = session.eval(f"local t=SM.refs[{ref}].card_code_list;return t[13332685],t[19899073],t[55397172]")
            self.assertEqual(result, [True, True, True])
            countlimits = [e for e in it.instances if e.effective("SetCode") and
                           getattr(e.effective("SetCode"), "name", "") == "EVENT_RELEASE"]
            self.assertEqual(countlimits[0].effective("SetCountLimit"), 49721685)
        finally:
            session.close()
