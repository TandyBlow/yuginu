# -*- coding: utf-8 -*-
"""closure 失败输出合同：构造/折叠两条失败路径口径一致 + 冻结分母。"""
import json
import pathlib
import shutil
import sys
import unittest
from unittest.mock import patch

from .. import closure_base
from ..closure_run import run
from ..closure_structure import build as real_build
from .test_closure_isolation import WORK, _jsonl

DOCS_PATH = pathlib.Path(__file__).resolve().parents[2] / 'docs/wire'
sys.path.insert(0, str(DOCS_PATH))

import verify_closure_contract as contract  # noqa: E402
import verify_closure_contract_run as run_pins  # noqa: E402


class FailureContractTests(unittest.TestCase):
    def setUp(self):
        shutil.rmtree(WORK, ignore_errors=True)

    def tearDown(self):
        shutil.rmtree(WORK, ignore_errors=True)

    def _fault_build_for(self, path):
        def fault(row, versions):
            if row['path'] == path:
                raise ValueError('review_fault_one_root')
            return real_build(row, versions)
        return fault

    def _assert_failed_card_contract(self, path, audit_stage,
                                    base_pass=5):
        cards = _jsonl(WORK / 'closure_cards.jsonl')
        bad = next(c for c in cards if c.get('path') == path)
        self.assertEqual(bad['translation_status'], 'audit_failed')
        self.assertEqual(bad['claimed'], 0)
        self.assertEqual(bad['base_verified'], [])
        self.assertEqual(bad['failures'], [{'stage': audit_stage,
                                            'key': path,
                                            'reason_code': 'missing_record'}])
        healthy = [c for c in cards if c['scope'] == 'root'
                   and c['path'] != path]
        self.assertEqual(len(healthy), 7)
        self.assertTrue(all(c['translation_status'] == 'closed'
                            for c in healthy))
        records = _jsonl(WORK / 'closure_records.jsonl')
        self.assertFalse(any(r['id'].startswith(path + '#') for r in records))
        payload = json.loads((WORK / 'closure_run.json').read_text(
            encoding='utf-8'))
        counts = payload['counts']
        self.assertEqual(payload['exit_code'], 1)
        self.assertEqual(counts['root_base'], 5)
        self.assertEqual(counts['root_total'], 272)
        self.assertEqual(counts['root_open'], 267)
        self.assertEqual(counts['base_pass'], base_pass)
        self.assertEqual(counts['base_fail'], 0)
        self.assertEqual(counts['cards_audit_failed'], 1)
        self.assertEqual(contract.validate(WORK),
                         ['unclaimed_nonzero:%d' % counts['unclaimed']])
        return records, bad

    def test_construction_fault_without_base_keeps_contract(self):
        with patch('script_model.wire.closure_structure.build',
                   self._fault_build_for('script/c11125718.lua')):
            self.assertEqual(run(str(WORK)), 1)
        records, _bad = self._assert_failed_card_contract(
            'script/c11125718.lua', 'records', base_pass=5)
        self.assertEqual(len(records), 342 - 17)

    def test_construction_and_fold_faults_agree(self):
        """同一张带 R_base 的卡：构造故障与折叠故障的记录与卡行必须一致。"""
        with patch('script_model.wire.closure_structure.build',
                   self._fault_build_for('script/c64342551.lua')):
            self.assertEqual(run(str(WORK)), 1)
        construct_records = (WORK / 'closure_records.jsonl').read_bytes()
        construct_cards = (WORK / 'closure_cards.jsonl').read_bytes()
        construct = _jsonl(WORK / 'closure_records.jsonl')
        construct_card = next(
            c for c in _jsonl(WORK / 'closure_cards.jsonl')
            if c.get('path') == 'script/c64342551.lua')
        self.assertEqual(construct_card['base_verified'], [])
        self.assertEqual(contract.validate(WORK),
                         ['unclaimed_nonzero:27'])
        shutil.rmtree(WORK, ignore_errors=True)
        real_row = closure_base.base_row

        def fault_row(item, rules, atoms):
            if item['id'].startswith('script/c64342551.lua#'):
                raise ValueError('review_fold_fault_one_root')
            return real_row(item, rules, atoms)

        with patch('script_model.wire.closure_fold._base_row', fault_row):
            self.assertEqual(run(str(WORK)), 1)
        folded = _jsonl(WORK / 'closure_records.jsonl')
        folded_card = next(c for c in _jsonl(WORK / 'closure_cards.jsonl')
                           if c.get('path') == 'script/c64342551.lua')
        self.assertEqual([json.dumps(r, sort_keys=True) for r in construct],
                         [json.dumps(r, sort_keys=True) for r in folded])
        self.assertEqual(construct_card, folded_card)
        # 复核实测两份产物整文件逐字节相同：直接固定整文件比较，不只比坏卡行
        self.assertEqual(construct_records,
                         (WORK / 'closure_records.jsonl').read_bytes())
        self.assertEqual(construct_cards,
                         (WORK / 'closure_cards.jsonl').read_bytes())
        self.assertEqual(contract.validate(WORK), ['unclaimed_nonzero:27'])


class CountPinTests(unittest.TestCase):
    """冻结分母字面 pin：重算值必须同时等于合同字面与 roster counts 行。"""

    WANT = {'root_cards': 8, 'root_total': 272, 'root_open': 267,
            'root_base': 5, 'domain_keys': 75}

    def test_valid_counts_pass(self):
        self.assertEqual(run_pins.pin_crosscheck(dict(self.WANT)), [])

    def test_contract_pin_detects_total_drift(self):
        want = dict(self.WANT, root_total=273)
        self.assertEqual(run_pins.pin_crosscheck(want),
                         ['count_pin:root_total', 'count_pin:R_total'])

    def test_contract_pin_detects_universe_drift(self):
        want = dict(self.WANT, domain_keys=76)
        self.assertEqual(run_pins.pin_crosscheck(want),
                         ['count_pin:domain_keys', 'count_pin:universe_open'])


if __name__ == '__main__':
    unittest.main()
