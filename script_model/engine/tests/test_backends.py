"""共同支持功能的 Python live 与 V2 原生编译后端对照：装载装配段一致。"""
import unittest

from .test_native import AVAILABLE
from script_model.consume.helpers import LibRegistry
from script_model.consume.interp import Interp
from script_model.engine.adapter import Adapter
from script_model.engine.corpus import Corpus
from script_model.engine.run import run
from script_model.engine.scenarios import scenario
from script_model.engine.session import Session

_ENGINE_NAMES = ("Effect", "Duel", "Card", "Group")


def normalize(events):
    """(调用名, (实参 kind,code)) 序列；引用号两边独立不比，常量必须一致。"""
    out = []
    for e in events:
        name = e.get("name") or ""
        head = name.split(".", 1)[0]
        if head not in _ENGINE_NAMES:
            continue
        args = tuple(
            (a.get("kind"), a.get("code")) if isinstance(a, dict) else a
            for a in e.get("args", []))
        out.append((name, args))
    return out


def load_phase(events):
    """原生分支的装载装配段：scenario.begin 之前（含库初始化，两边共有）。"""
    out = []
    for e in events:
        if (e or {}).get("name") in ("scenario.begin", "scenario.done"):
            break
        out.append(e)
    return out


@unittest.skipUnless(AVAILABLE, "同版 Windows 引擎不在本机")
class TestBackendParity(unittest.TestCase):
    def test_load_assembly_matches_native_compile(self):
        corpus = Corpus()
        try:
            case = scenario("backend_probe", 2139640, 2, "")
            native = run(corpus, case, "v2")
            self.assertEqual(native["errors"], [])
            marks = [e.get("name") for e in native["events"]]
            self.assertIn("scenario.done", marks)   # 窗口自证完成
            live = self._live_calls(corpus)
            window = normalize(load_phase(native["events"]))
            # 共同支持的功能（装载装配）：Python 发出的调用序列必须与
            # 原生编译后端同序同参，作窗口前缀；其后是 harness 自身装配。
            self.assertGreaterEqual(len(window), len(live))
            self.assertEqual(window[:len(live)], normalize(live))
        finally:
            corpus.close()

    def _live_calls(self, corpus):
        session = Session(corpus, 2139640)
        try:
            adapter = Adapter(session)
            registry = LibRegistry(corpus.document,
                                   corpus.baseline["libs_sha256"])
            pre = session.observations()
            d = corpus.document("script/c2139640.lua")
            Interp(d, registry, adapter=adapter).run()
            return session.observations()[len(pre):]
        finally:
            session.close()


if __name__ == "__main__":
    unittest.main()
