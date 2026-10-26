# -*- coding: utf-8 -*-
"""v8 负例（驱动级）：参数阶段失败整卡原子性——贡献零残留、分账诚实。"""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from ..export_v8 import run_export_v8
from .reasons_fixtures import name
from .v8_fixtures import COV, Env

ACOV = "semantics-actions-coverage.json"
RCOV = "semantics-reasons-coverage.json"
PROJ_A = ("key_check", "by_family", "dimension_instances", "dimensions")
PROJ_R = ("key_check", "by_family", "reasons", "unique_reason_pointers",
          "unique_term_pointers")


def _find(node, method, out):
    if isinstance(node, dict):
        if node.get("node") == "Call" \
                and (node.get("callee") or {}).get("name") == method:
            out.append(node)
        for value in node.values():
            _find(value, method, out)
    elif isinstance(node, list):
        for value in node:
            _find(value, method, out)


def _break_call(doc, method, idx, value):
    calls = []
    _find(doc, method, calls)
    assert len(calls) == 1, method
    calls[0]["args"][idx] = value


def _load(folder, name):
    return json.loads((Path(folder) / name).read_text(encoding="utf-8"))


class StageAtomicityTests(unittest.TestCase):
    def _run_broken(self, method, idx, value):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = Env(tmp.name)
        clean = env.rows()
        env.tamper_card(2, lambda d: _break_call(d, method, idx, value))
        code, reason = env.rerun("fail")
        folder = Path(tmp.name) / "fail"
        return env, folder, code, reason, clean

    def _assert_card2_dropped(self, env, folder, clean, stage):
        cov = _load(folder, COV)
        ps = cov["parameters_summary"]
        self.assertEqual((ps["parameter_error_cards"], ps["error_stages"]),
                         (1, {"actions": 0, "reasons": 0, "assembly": 0}
                          | {stage: 1}))
        self.assertEqual(ps["rows"], 8)
        self.assertEqual(cov["semantics_summary"]["semantic_error_cards"], 0)
        rows, guard_paths = env.committed("fail")
        self.assertNotIn("script/c2.lua", guard_paths)
        self.assertEqual([r for r in rows if r["path"] == "script/c2.lua"],
                         [])
        c1 = [r for r in rows if r["path"] == "script/c1.lua"]
        self.assertEqual(c1, [r for r in clean
                              if r["path"] == "script/c1.lua"])
        per = {r["path"]: r["status"] for r in cov["per_card"]}
        self.assertEqual(per["script/c2.lua"], "error")
        gaps = [json.loads(line) for line in
                (folder / "gaps.jsonl").read_text(encoding="utf-8")
                .splitlines()]
        c2_gaps = [g for g in gaps if g["path"] == "script/c2.lua"]
        self.assertEqual(len(c2_gaps), 1)
        self.assertEqual(c2_gaps[0]["gap_kind"], "error")
        self.assertIn(f"parameter_{stage}",
                      c2_gaps[0]["detail"]["exception"])

    def _assert_pool_equals_card1_only(self, env, folder, stage):
        """池值=仅健康卡；只有失败层旁路与 v8 分母对齐（另一层旁路视角无
        损坏、仍含坏卡，不作为 v8 错误运行的对照基准）。"""
        cov = _load(folder, COV)
        hush = contextlib.redirect_stdout(io.StringIO())
        with hush:
            self.assertEqual(run_export_v8(env.db, str(folder / "only1"),
                                           cards=[1]), (0, None))
            from ..actions_run import run_actions
            from ..reasons_run import run_reasons
            acts_code = run_actions(env.db, str(folder / "acts2"))
            reas_code = run_reasons(env.db, str(folder / "reas2"))
        self.assertEqual(acts_code, (1 if stage == "actions" else 0, None))
        self.assertEqual(reas_code, (1 if stage == "reasons" else 0, None))
        only = _load(folder / "only1", COV)
        for key in ("special_summon_protocol", "record_accounting",
                    "families"):
            self.assertEqual(cov[key], only[key], key)
        ps = cov["parameters_summary"]
        if stage == "reasons":
            self.assertEqual(ps["reasons"],
                             {k: _load(folder / "reas2", RCOV)[k]
                              for k in PROJ_R})
        else:
            self.assertEqual(ps["actions"],
                             {k: _load(folder / "acts2", ACOV)[k]
                              for k in PROJ_A})
        other = ps["actions"] if stage == "reasons" else ps["reasons"]
        self.assertEqual((other["key_check"]["records"],
                          other["key_check"]["unique_path_site_atom"]),
                         (8, 8))

    def test_actions_stage_failure_whole_card_rolled_back(self):
        env, folder, code, reason, clean = self._run_broken(
            "SendtoDeck", 2, {"node": ""})
        self.assertEqual((code, reason), (1, None))
        self._assert_card2_dropped(env, folder, clean, "actions")
        self._assert_pool_equals_card1_only(env, folder, "actions")

    def test_reasons_stage_failure_whole_card_rolled_back(self):
        env, folder, code, reason, clean = self._run_broken(
            "Remove", 2, {"node": "BinOp", "op": "", "lhs": name("a"),
                          "rhs": name("b")})
        self.assertEqual((code, reason), (1, None))
        self._assert_card2_dropped(env, folder, clean, "reasons")
        self._assert_pool_equals_card1_only(env, folder, "reasons")

    def test_first_record_success_still_rolled_back(self):
        env, folder, _code, _reason, clean = self._run_broken(
            "SendtoDeck", 2, {"node": ""})
        first = next(r for r in clean if r["path"] == "script/c2.lua"
                     and r["atom_type"] == "SEND_TO_GY")
        rows = env.rows(folder="fail")
        self.assertNotIn((first["path"], first["site"], first["atom_type"]),
                         {(r["path"], r["site"], r["atom_type"])
                          for r in rows})


if __name__ == "__main__":
    unittest.main()
