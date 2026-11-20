# -*- coding: utf-8 -*-
"""closure 逐卡隔离回归：单卡构造异常零提交、健康卡继续交付、退出码 1。"""
import json
import pathlib
import shutil
import sys
import unittest
from unittest.mock import patch

from .. import closure_base, closure_fidelity_v2
from ..closure_run import run
DOCS_PATH = pathlib.Path(__file__).resolve().parents[2] / 'docs/wire'
sys.path.insert(0, str(DOCS_PATH))

import verify_closure_contract as contract  # noqa: E402
from ..closure_structure import build as real_build

WORK = pathlib.Path(__file__).resolve().parents[2] / \
    '_out/closure_tests/isolation'


def _jsonl(path):
    return [json.loads(line) for line in path.read_text(
        encoding='utf-8').splitlines() if line]


def _fault_one_card(row, versions):
    if row['path'] == 'script/c11125718.lua':
        raise ValueError('review_fault_one_root')
    return real_build(row, versions)


class IsolationTests(unittest.TestCase):
    def setUp(self):
        shutil.rmtree(WORK, ignore_errors=True)

    def tearDown(self):
        shutil.rmtree(WORK, ignore_errors=True)

    def test_single_card_failure_is_isolated(self):
        with patch('script_model.wire.closure_structure.build',
                   _fault_one_card):
            code = run(str(WORK))
        self.assertEqual(code, 1)
        for name in ('closure_records.jsonl', 'closure_cards.jsonl',
                     'closure_run.json'):
            self.assertTrue((WORK / name).is_file(), name)
        cards = _jsonl(WORK / 'closure_cards.jsonl')
        bad = next(c for c in cards if c.get('path') == 'script/c11125718.lua')
        self.assertEqual(bad['translation_status'], 'audit_failed')
        self.assertEqual(bad['claimed'], 0)
        self.assertTrue(any(f['reason_code'] == 'missing_record'
                            for f in bad['failures']))
        healthy = [c for c in cards
                   if c['scope'] == 'root' and c['path'] != bad['path']]
        self.assertEqual(len(healthy), 7)
        self.assertTrue(all(c['translation_status'] == 'closed'
                            for c in healthy))
        records = _jsonl(WORK / 'closure_records.jsonl')
        self.assertFalse(any(r['id'].startswith('script/c11125718.lua#')
                             for r in records))
        run_json = json.loads((WORK / 'closure_run.json').read_text(
            encoding='utf-8'))
        self.assertEqual(run_json['counts']['cards_audit_failed'], 1)
        self.assertEqual(run_json['exit_code'], 1)

    def test_domain_fidelity_failure_propagates(self):
        real_report = closure_fidelity_v2.report

        def fake_report(src, doc, names):
            if list(names) == ['Auxiliary.AddCodeList']:
                return None
            return real_report(src, doc, names)

        with patch('script_model.wire.closure_fidelity_v2.report',
                   fake_report):
            code = run(str(WORK))
        self.assertEqual(code, 1)
        cards = _jsonl(WORK / 'closure_cards.jsonl')
        dom = next(c for c in cards
                   if c.get('domain_id') == 'Auxiliary.AddCodeList')
        self.assertEqual(dom['translation_status'], 'gap_listed')
        self.assertEqual(dom['claimed'], dom['instances_total'])
        self.assertTrue(any(f['stage'] == 'fidelity'
                            and f['reason_code'] == 'fidelity_mismatch'
                            for f in dom['failures']))
        for path in dom['supports_roots']:
            root = next(c for c in cards if c.get('path') == path)
            self.assertEqual(root['translation_status'], 'gap_listed')
            self.assertTrue(any(f['reason_code'] == 'domain_open'
                                for f in root['failures']))
        records = _jsonl(WORK / 'closure_records.jsonl')
        self.assertEqual(len(records), 342)

    def test_domain_failure_isolated(self):
        def fault_domain(row, versions):
            if row['function'] == 'Auxiliary.AddCodeList':
                raise ValueError('review_fault_one_domain')
            return real_build(row, versions)

        with patch('script_model.wire.closure_structure.build',
                   fault_domain):
            code = run(str(WORK))
        self.assertEqual(code, 1)
        cards = _jsonl(WORK / 'closure_cards.jsonl')
        dom = next(c for c in cards
                   if c.get('domain_id') == 'Auxiliary.AddCodeList')
        self.assertEqual(dom['translation_status'], 'audit_failed')
        self.assertEqual(dom['claimed'], 0)
        for path in dom['supports_roots']:
            root = next(c for c in cards if c.get('path') == path)
            self.assertNotEqual(root['translation_status'], 'closed')

    def test_domain_open_dependency_propagates(self):
        """被依赖域不闭合 → 调用域必须开放并落 domain_open 账。"""
        def fault_domain(row, versions):
            if row['function'] == 'Auxiliary.AddCodeList':
                raise ValueError('review_failed_dependency_domain')
            return real_build(row, versions)

        with patch('script_model.wire.closure_structure.build',
                   fault_domain):
            code = run(str(WORK))
        self.assertEqual(code, 1)
        cards = _jsonl(WORK / 'closure_cards.jsonl')
        dom = {c['domain_id']: c for c in cards if c['scope'] == 'domain'}
        self.assertEqual(dom['Auxiliary.AddCodeList']['translation_status'],
                         'audit_failed')
        self.assertEqual(dom['Auxiliary.EnableChangeCode'][
            'translation_status'], 'gap_listed')
        self.assertEqual(dom['Auxiliary.EnableChangeCode']['claimed'],
                         dom['Auxiliary.EnableChangeCode']['instances_total'])
        self.assertEqual(dom['Auxiliary.EnableChangeCode']['failures'],
                         [{'stage': 'fold', 'key': 'Auxiliary.AddCodeList',
                           'reason_code': 'domain_open'}])
        for path in dom['Auxiliary.EnableChangeCode']['supports_roots']:
            root = next(c for c in cards if c.get('path') == path)
            self.assertEqual(root['translation_status'], 'gap_listed')

    def test_fold_failure_is_isolated(self):
        """折叠期异常同样逐卡事务：零记录提交 + 三件产物 + 健康卡交付。"""
        real_row = closure_base.base_row

        def fault_row(item, rules, atoms):
            if item['id'].startswith('script/c64342551.lua#'):
                raise ValueError('review_fold_fault_one_root')
            return real_row(item, rules, atoms)

        with patch('script_model.wire.closure_fold._base_row', fault_row):
            code = run(str(WORK))
        self.assertEqual(code, 1)
        for name in ('closure_records.jsonl', 'closure_cards.jsonl',
                     'closure_run.json'):
            self.assertTrue((WORK / name).is_file(), name)
        cards = _jsonl(WORK / 'closure_cards.jsonl')
        bad = next(c for c in cards if c.get('path') == 'script/c64342551.lua')
        self.assertEqual(bad['translation_status'], 'audit_failed')
        self.assertEqual(bad['claimed'], 0)
        self.assertEqual(bad['failures'],
                         [{'stage': 'records', 'key': 'script/c64342551.lua',
                           'reason_code': 'missing_record'}])
        self.assertEqual(bad['base_verified'], [])
        healthy = [c for c in cards if c['scope'] == 'root'
                   and c['path'] != bad['path']]
        self.assertEqual(len(healthy), 7)
        self.assertTrue(all(c['translation_status'] == 'closed'
                            for c in healthy))
        records = _jsonl(WORK / 'closure_records.jsonl')
        self.assertFalse(any(r['id'].startswith('script/c64342551.lua#')
                             for r in records))
        self.assertEqual(len(records), 315)
        run_json = json.loads((WORK / 'closure_run.json').read_text(
            encoding='utf-8'))
        self.assertEqual(run_json['counts']['cards_audit_failed'], 1)
        self.assertEqual(run_json['exit_code'], 1)
        self.assertEqual(contract.validate(WORK), ['unclaimed_nonzero:27'])


if __name__ == '__main__':
    unittest.main()
