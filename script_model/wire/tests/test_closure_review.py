# -*- coding: utf-8 -*-
"""closure 独立复核整改回归：28 项产物错件 + 四个入口接线 + 嵌套合同。"""
import contextlib
import io
import json
import pathlib
import shutil
import sys
import unittest

from .closure_mutations_cases import mutations
from .test_closure_records import build_artifacts

DOCS = pathlib.Path(__file__).resolve().parents[2] / 'docs/wire'
sys.path.insert(0, str(DOCS))

import verify_closure_contract as contract  # noqa: E402
import verify_closure_fidelity as fidelity  # noqa: E402
import verify_closure_independent as independent  # noqa: E402
import verify_closure_payloads as payloads  # noqa: E402
import verify_closure_replay as replay  # noqa: E402
import verify_closure_rows as rows  # noqa: E402


def _jsonl(path):
    return [json.loads(line) for line in path.read_text(
        encoding='utf-8').splitlines() if line]


class ReviewRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = build_artifacts()
        cls.records = _jsonl(cls.out / 'closure_records.jsonl')
        cls.cards = _jsonl(cls.out / 'closure_cards.jsonl')
        cls.run_json = json.loads((cls.out / 'closure_run.json').read_text(
            encoding='utf-8'))
        cls.work = pathlib.Path(__file__).resolve().parents[2] / \
            '_out/closure_tests/review'

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.work, ignore_errors=True)

    def _write(self, records, cards, run, sort_keys=True):
        shutil.rmtree(self.work, ignore_errors=True)
        self.work.mkdir(parents=True)
        (self.work / 'closure_records.jsonl').write_text(
            '\n'.join(json.dumps(r, ensure_ascii=False, sort_keys=sort_keys)
                      for r in records) + '\n', encoding='utf-8',
            newline='\n')
        (self.work / 'closure_cards.jsonl').write_text(
            '\n'.join(json.dumps(c, ensure_ascii=False, sort_keys=sort_keys)
                      for c in cards) + '\n', encoding='utf-8',
            newline='\n')
        (self.work / 'closure_run.json').write_text(
            json.dumps(run, ensure_ascii=False, sort_keys=True) + '\n',
            encoding='utf-8', newline='\n')

    def test_positive_control(self):
        self._write(self.records, self.cards, self.run_json)
        self.assertEqual(contract.validate(self.work), [])

    def test_all_review_mutations_rejected(self):
        for name, rs, cs, ru in mutations(self.records, self.cards,
                                          self.run_json):
            with self.subTest(case=name):
                self._write(rs, cs, ru, sort_keys=name != 'key_order')
                self.assertNotEqual(contract.validate(self.work), [])

    def test_each_entry_rejects_shared_defect(self):
        rs, cs, ru = None, None, None
        for name, a, b, c in mutations(self.records, self.cards,
                                       self.run_json):
            if name == 'wrong_handler_known_definition':
                rs, cs, ru = a, b, c
                break
        self._write(rs, cs, ru)
        base = replay.context(payloads)
        old_argv = sys.argv
        try:
            sys.argv = ['verify_closure_fidelity.py', str(self.work)]
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(rows.main(self.work), 1)
                self.assertEqual(replay.main(self.work, base), 1)
                self.assertEqual(independent.main(self.work), 1)
                self.assertEqual(fidelity.main(), 1)
        finally:
            sys.argv = old_argv
