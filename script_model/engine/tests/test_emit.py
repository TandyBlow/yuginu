"""编译边界和帧的纯测试；原生含义验证在 test_native 中执行。"""
import unittest

from script_model.engine.emitexpr import EmitError, expr
from script_model.engine.emitsteps import script
from script_model.engine.frames import decode
from script_model.consume.tests import fx


class TestCompilerGuards(unittest.TestCase):
    def test_unknown_expression_refuses(self):
        with self.assertRaises(EmitError):
            expr({"node": "UnknownEngineExpression"})

    def test_missing_declaration_span_refuses(self):
        with self.assertRaises(EmitError):
            script(fx.script(1, {"s.initial_effect": fx.init_fn()}, []))

    def test_frames_detect_truncation_and_duplicates(self):
        log = {"type": 2, "message": "SM_FRAME 1:1:2:61"}
        with self.assertRaises(ValueError):
            decode([log])
        with self.assertRaises(ValueError):
            decode([log, log])

    def test_frames_restore_unicode_bytes(self):
        data = "SM_EVENT 中文".encode("utf-8")
        logs = [{"type": 2, "message": f"SM_FRAME 1:{i+1}:2:{part.hex()}"}
                for i, part in enumerate((data[:10], data[10:]))]
        self.assertEqual(decode(logs), ["SM_EVENT 中文"])
