"""stub 会话下的不可用降级：create/clone/helper/注册失败不穿透执行器。"""
import unittest

from script_model.consume.helpers import HelperEntry
from script_model.consume.values import CardRef, EffectInstance, Site
from script_model.engine.adapter import Adapter, Unavailable


class Boom:
    """lua() 可解析（有 cid/card），eval 必失败：隔离层专测降级路径。"""
    cid = 1
    card = {"ref": 1}

    def eval(self, body):
        raise Unavailable("stub unavailable")


def _site(span=7):
    return Site("script/x.lua", "s.initial_effect", span, "e1")


class TestUnavailableContainment(unittest.TestCase):
    def setUp(self):
        self.adapter = Adapter(Boom())
        self.site = _site()

    def test_create_failure_contained(self):
        inst = EffectInstance(self.site, "create", card=CardRef(1))
        self.assertFalse(self.adapter.create(inst, self.site))
        self.assertTrue(inst.native_pending)
        self.assertNotIn("native_id", vars(inst))
        self.assertEqual(self.adapter.failures[0]["note"],
                         "Effect.CreateEffect")
        self.assertEqual(self.adapter.failures[0]["site"]["span"], 7)

    def test_clone_failure_contained(self):
        src = EffectInstance(self.site, "create", card=CardRef(1))
        dst = EffectInstance(self.site, "clone", card=CardRef(1), parent=src)
        self.assertFalse(self.adapter.clone(src, dst, self.site))
        self.assertTrue(dst.native_pending)
        self.assertEqual(self.adapter.failures[0]["note"], "Clone")

    def test_helper_failure_contained(self):
        entry = HelperEntry("AddCodeList", {"node": "FunctionDef"}, "p", "k",
                            True, "sha")
        self.assertFalse(self.adapter.helper(entry, [], self.site))
        self.assertEqual(self.adapter.failures[0]["note"],
                         "helper:AddCodeList")

    def test_register_failure_contained(self):
        inst = EffectInstance(self.site, "create", card=CardRef(1))
        self.assertFalse(self.adapter.try_register(inst, [inst], CardRef(1),
                                                   self.site))
        self.assertTrue(inst.native_pending)
        self.assertEqual(self.adapter.failures[0]["note"], "RegisterEffect")

    def test_unavailable_never_escapes(self):
        with self.assertRaises(Unavailable):
            self.adapter.invoke("Effect.CreateEffect", [CardRef(1)])
        # 但四个入口都必须吞掉并降级（上面各例已断言返回 False）


if __name__ == "__main__":
    unittest.main()
