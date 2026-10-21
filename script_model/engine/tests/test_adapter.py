"""live 适配的上下文隔离、副作用和缺值降级。"""
import unittest

from .test_native import AVAILABLE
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

    def test_all_47_existing_requests_consumed_without_hiding_other_pending(self):
        result = runtime_report(self.corpus)
        self.assertEqual(result["resolved_total"], 47)
        self.assertTrue(result["requests_passed"])
        self.assertTrue(result["input_unchanged"])
        self.assertEqual(result["runtime_requests_pending"], 0)
        self.assertEqual(result["counts"], {"executed_structural": 74, "handler_scope": 2})
        self.assertEqual(result["native_actions_pending"], 1)
        other = next(r for r in result["rows"] if r["path"] == "script/c72705654.lua")
        self.assertEqual(other["native_actions_pending"][0]["note"], "SetCode")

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
