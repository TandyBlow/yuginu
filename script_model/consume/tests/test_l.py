# -*- coding: utf-8 -*-
"""consume.tests.test_l — 库 helper（验收 §2：L1、L13、L14、L15）。

L1 用真库（v2.sqlite3）读同版 utility.lua 函数体执行；L13 对全量 76 条
逐条状态报告对表 baseline.json；L14 验证哈希拒绝与未支持 helper 明示；
L15 验证两次 helper 调用的闭包捕获互不串用。缺真库时 L1/L13 跳过。
"""
import json
import os
import unittest
from pathlib import Path

from . import fx
from .fx import call, const, field, lit, name

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, "..", "..", ".."))
_DB = os.path.join(_ROOT, "script_model", "_out", "v2.sqlite3")
_TSV = os.path.join(_ROOT, "script_model", "docs", "consume",
                    "lib-created-effects.tsv")
_BASE = os.path.join(_ROOT, "script_model", "docs", "consume",
                     "baseline.json")


def _conn():
    import sqlite3
    return sqlite3.connect(_DB)


def _registry(conn, expected=None):
    from script_model.consume.helpers import LibRegistry
    if expected is None:
        expected = json.loads(Path(_BASE).read_text(encoding="utf-8"))["libs_sha256"]

    def loader(path):
        row = conn.execute("select json from v2_script where path=?",
                           (path,)).fetchone()
        return json.loads(row[0]) if row else None

    return LibRegistry(loader, expected)


def _real_db():
    return os.path.exists(_DB)


@unittest.skipUnless(_real_db(), "v2.sqlite3 不在本机")
class TestL1GraveCheck(unittest.TestCase):
    def test_l1_real_lib_execution(self):
        # c10928224/e0：Type、EVENT_TO_GRAVE、Condition 与注册；Condition
        # 挂函数引用不执行；定义/引用/注册全部来自同版库函数体
        from script_model.consume import Interp
        conn = _conn()
        reg = _registry(conn)
        d = json.loads(conn.execute(
            "select json from v2_script where path='script/c10928224.lua'"
        ).fetchone()[0])
        snap = fx.snapshot(d)
        it = Interp(d, reg).run()
        self.assertIsNone(it.halted)
        e0 = fx.by_id(it, it.claimed["e0"]["effect"])
        self.assertEqual(e0.site.path, "script/utility.lua")
        self.assertEqual(e0.site.span, 1500)       # helper 内创建位置
        self.assertEqual(e0.effective("SetCode").name, "EVENT_TO_GRAVE")
        cond = e0.handler_map().get("condition")
        self.assertEqual(getattr(cond, "key", None),
                         "Auxiliary.ThisCardInGraveAlreadyCheckReg")
        self.assertEqual(e0.registrations[0]["via"], "c:RegisterEffect")
        self.assertEqual(e0.registrations[0]["span"], 1504)
        # Condition 未被执行：其函数体无任何事件
        self.assertNotIn("Auxiliary.ThisCardInGraveAlreadyCheckReg",
                         {e["fn"] for e in it.events})
        # 卡侧 e0 记录被这次装配认领；输入不变
        self.assertEqual(it.claimed.get("e0", {}).get("effect"), e0.id)
        self.assertTrue(fx.unchanged(d, snap))


@unittest.skipUnless(_real_db() and os.path.exists(_TSV), "真库/TSV 不在本机")
class TestL13All76(unittest.TestCase):
    def test_l13_every_row_reported_once(self):
        from collections import Counter
        from script_model.consume.runner import consume_rows, load_rows
        conn, base = _conn(), json.loads(Path(_BASE).read_text(encoding="utf-8"))
        rows = load_rows(_TSV)
        self.assertEqual(len(rows), 76)
        reg = _registry(conn)
        out, unchanged = consume_rows(conn, reg, rows)
        self.assertTrue(unchanged)
        self.assertEqual(len(out), 76)                     # 恰好各一次
        self.assertEqual(len({(r["path"], r["node_id"]) for r in out}), 76)
        want = Counter(base["helper_counts"])
        got = Counter(r["helper"] for r in out)
        self.assertEqual(got, want)                        # 12 入口计数一致
        allowed = {"executed_structural", "helper_pending", "handler_scope",
                   "exec_error", "input_gap", "record_missing"}
        stat = Counter(r["status"] for r in out)
        self.assertTrue(set(stat) <= allowed)
        self.assertEqual(stat, {"executed_structural": 74, "handler_scope": 2})
        for r in out:
            if r["helper"] == "aux.AddThisCardInGraveAlreadyCheck":
                self.assertEqual(r["status"], "executed_structural",
                                 r["detail"])
            elif r["function"].endswith("initial_effect"):
                self.assertEqual(r["status"], "executed_structural", r["detail"])
            else:
                # 运行期 handler 内创建（如 @operation/@regop）：载入期不进入
                self.assertEqual(r["status"], "handler_scope", r["detail"])


class TestL14HashAndUnsupported(unittest.TestCase):
    def test_hash_mismatch_refuses(self):
        reg = _registry(_conn() if _real_db() else None, expected={
            "script/utility.lua": "0" * 64})
        if not _real_db():
            self.skipTest("真库不在本机")
        from script_model.consume.helpers import LibRefused
        with self.assertRaises(LibRefused):
            reg.script("script/utility.lua")

    def test_unsupported_helper_explicit(self):
        # 未支持 helper：找到定义也不得报告成功（L14）
        d = fx.script(10000031, {"s.initial_effect": fx.init_fn(
            fx.local_(["e1"], [call(field(name("aux"),
                                     "AddRitualProcGreater2"),
                                    name("c"))]),
        )}, [fx.record("e1", creation=call(
            field(name("aux"), "AddRitualProcGreater2"), name("c")))])
        reg = _fake_registry()
        it = fx.run(d, reg)
        self.assertEqual(it.claimed.get("e1"), None)  # 未冒充已执行
        kinds = [e["kind"] for e in it.events]
        self.assertIn("helper_pending", kinds)


def _fake_registry():
    from script_model.consume.helpers import LibRegistry
    return LibRegistry(loader=lambda p: None)


class TestL15CaptureIsolation(unittest.TestCase):
    def test_two_calls_no_capture_bleed(self):
        # 闭包捕获分别来自两次 helper 调用：不串用最后一次的 filter
        import script_model.consume.helpers as H
        saved = H.SUPPORTED
        H.SUPPORTED = saved | {"MakeWithFilter"}
        try:
            util = {"node": "CardScript", "format_version": "2.0",
                    "kind": "lib",
                    "source": {"node": "SourceRef",
                               "path": "script/utility.lua",
                               "sha256": "bb" * 32, "zip_sha256": "bb" * 32},
                    "functions": {"Auxiliary.MakeWithFilter": fx.fndef(
                        ["c", "filter"],
                        fx.local_(["e1"], [fx.create()]),
                        fx.callstep(fx.invoke(name("e1"), "SetOperation",
                                              name("filter"))),
                        {"node": "ReturnStep", "values": [name("e1")]}),
                    }, "effects": [], "status": "complete",
                    "unexplained_ids": []}

            def loader(p):
                return util if p == "script/utility.lua" else None

            from script_model.consume.helpers import LibRegistry
            reg = LibRegistry(loader, {})
            d = fx.script(10000032, {
                "s.initial_effect": fx.init_fn(
                    fx.local_(["e1"], [call(field(name("aux"),
                                              "MakeWithFilter"),
                                            name("c"),
                                            field(name("s"), "f1"))]),
                    fx.local_(["e2"], [call(field(name("aux"),
                                              "MakeWithFilter"),
                                            name("c"),
                                            field(name("s"), "f2"))]),
                ),
                "s.f1": fx.fndef(["e", "c"]),
                "s.f2": fx.fndef(["e", "c"]),
            }, [])
            it = fx.run(d, reg)
            self.assertIsNone(it.halted)
            e1, e2 = it.instances[0], it.instances[1]  # 按创建序
            self.assertIsNot(e1, e2)                       # 两次独立实例
            self.assertEqual(e1.handler_map()["operation"].name,
                             "s.f1")                       # 捕获不串用
            self.assertEqual(e2.handler_map()["operation"].name, "s.f2")
        finally:
            H.SUPPORTED = saved


class TestDeferredReturnPending(unittest.TestCase):
    def test_deferred_without_adapter_yields_pending_not_nil(self):
        # 结构模式：DEFERRED helper 未执行，返回待求值而非确定的 nil，
        # 下游 SetCode 槽位保持 pending（P2 复核负例）
        from script_model.consume.helpers import LibRegistry
        from script_model.consume.values import PendingValue
        util = {"node": "CardScript", "format_version": "2.0", "kind": "lib",
                "source": {"node": "SourceRef", "path": "script/utility.lua",
                           "sha256": "cc" * 32, "zip_sha256": "cc" * 32},
                "functions": {"Auxiliary.RegisterMergedDelayedEvent_ToSingleCard":
                              fx.fndef(["c", "code", "events"],
                                       {"node": "ReturnStep",
                                        "values": [lit(0)]})},
                "effects": [], "status": "complete", "unexplained_ids": []}
        reg = LibRegistry(loader=lambda p: util
                          if p == "script/utility.lua" else None)
        d = fx.script(10000033, {"s.initial_effect": fx.init_fn(
            fx.local_(["custom_code"],
                      [call(field(name("aux"),
                                  "RegisterMergedDelayedEvent_ToSingleCard"),
                            name("c"), lit(72705654),
                            const("EVENT_SPSUMMON_SUCCESS"))]),
            fx.local_(["e3"], [fx.create()]),
            fx.callstep(fx.invoke(name("e3"), "SetCode",
                                  name("custom_code"))),
        )}, [])
        it = fx.run(d, reg)
        e3 = fx.instance_by_var(it, "e3")
        self.assertIsInstance(e3.effective("SetCode"), PendingValue)
        self.assertIn("side_effect_pending",
                      [e["kind"] for e in it.events])
        self.assertNotIn("helper_pending", [e["kind"] for e in it.events])


if __name__ == "__main__":
    unittest.main()
