# -*- coding: utf-8 -*-
"""v8 复核整改回归（47aedd9 独立复核四项 P2）：run 契约/摘要类型/输入契约。

每个负例=双份同步篡改→对应核验器必须拒收；输入契约负例改临时 DB
（build meta、零原子请求卡删行）。不触碰冻结件。
"""
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

from .export_fixtures import _card
from .reasons_fixtures import scripts
from .test_export_v8_verifier import _mutate_both, main_verifier
from .v8_fixtures import COV, RUN, Env

DOCS = str(Path(__file__).resolve().parents[2] / "docs" / "wire")
if DOCS not in sys.path:
    sys.path.insert(0, DOCS)
import verify_export_v8_summary as summary_verifier  # noqa: E402


def _core(env):
    return main_verifier.verify_core(
        env.root / "art", env.root / "repeat", env.v7,
        env.acts / "semantics-actions.jsonl",
        env.reas / "semantics-reasons.jsonl", db=str(env.db))


class RunContractTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.env = Env(self.tmp.name)
        self._runs = {folder: (self.env.root / folder / RUN).read_bytes()
                      for folder in ("art", "repeat")}

    def _restore_runs(self):
        for folder, data in self._runs.items():
            (self.env.root / folder / RUN).write_bytes(data)

    def test_positive_with_input_contract(self):
        self.assertEqual(_core(self.env)["rows"], 14)

    def _reject(self, name, mutate):
        _mutate_both(self.env, name, mutate)
        try:
            with self.assertRaises(AssertionError):
                _core(self.env)
        finally:
            self._restore_runs()

    def _reject_one_side(self, folder, mutate):
        path = self.env.root / folder / RUN
        doc = json.loads(path.read_text(encoding="utf-8"))
        mutate(doc)
        path.write_text(json.dumps(doc, ensure_ascii=False, indent=1)
                        + "\n", encoding="utf-8")
        try:
            with self.assertRaises(AssertionError):
                _core(self.env)
        finally:
            self._restore_runs()

    def test_counts_forged_rejected_by_artifacts(self):
        self._reject(RUN, lambda d: d.update(rows=999999, atoms=999999,
                                             gaps=999999))

    def test_repeat_run_wrong_version_marks_rejected(self):
        self._reject_one_side("repeat",
                              lambda d: d.update(schema="v6"))

    def test_run_boolean_markers_numeric_rejected(self):
        """复核 P2（eaaa44d）：1/1.0 不得冒充 sem/parameters 的 true——
        逐字段、逐副本独立负例，不与错误 schema 合并掩盖类型缺口。"""
        for field in ("sem", "parameters"):
            for forged in (1, 1.0):
                for scope in ("both", "repeat"):
                    with self.subTest(field=field, forged=forged,
                                      scope=scope):
                        mutate = (lambda d, f=field, v=forged:
                                  d.update(**{f: v}))
                        if scope == "both":
                            self._reject(RUN, mutate)
                        else:
                            self._reject_one_side("repeat", mutate)

    def test_run_missing_env_keys_or_extra_field_rejected(self):
        def strip(doc):
            for key in ("started_at", "wall_seconds", "db", "out"):
                doc.pop(key)
            doc["FORGED"] = 1
        self._reject(RUN, strip)


class SummaryTypeTests(unittest.TestCase):
    def test_bool_int_float_and_scope_notes_rejected(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = Env(tmp.name)

        def confuse(doc):
            ps = doc["parameters_summary"]
            ps["schema_version"] = True
            ps["parameter_error_cards"] = False
            ps["error_stages"] = dict.fromkeys(ps["error_stages"], False)
            ps["actions"]["dimension_instances"] = float(
                ps["actions"]["dimension_instances"])
            ps["scope_notes"] = {"actions": 123, "reasons": ["bad"]}

        _mutate_both(env, COV, confuse)
        with self.assertRaises(AssertionError):
            summary_verifier.verify(env.root / "art", str(env.db))


class InputContractTests(unittest.TestCase):
    def test_db_build_meta_invalid_rejected(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = Env(tmp.name)
        conn = sqlite3.connect(env.db)
        try:
            conn.execute("UPDATE meta SET value='0' "
                         "WHERE key='build_complete'")
            conn.execute("UPDATE meta SET value='FORGED' "
                         "WHERE key='build_zip_hash'")
            conn.commit()
        finally:
            conn.close()
        with self.assertRaises(AssertionError):
            _core(env)

    def test_missing_zero_atom_requested_source_rejected(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = Env(tmp.name, cards=scripts() + [_card(3)])
        self.assertEqual(json.loads((env.root / "art" / RUN)
                         .read_text(encoding="utf-8"))["rows"], 3)
        conn = sqlite3.connect(env.db)
        try:
            conn.execute("DELETE FROM v2_script WHERE path='script/c3.lua'")
            conn.commit()
        finally:
            conn.close()
        with self.assertRaises(AssertionError):
            _core(env)


if __name__ == "__main__":
    unittest.main()
