# -*- coding: utf-8 -*-
"""逐脚本验收判定：三种判定互斥，缺口与未判分开，待裁定项不算缺陷也不算通过。"""
import json
import pathlib
import sys
import tempfile
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[2] / 'docs/wire'
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import acceptance  # noqa: E402


def verification(path, agrees=10, unjudged=0, differs=0, statuses=None):
    return {'path': path, 'records': agrees + unjudged + differs,
            'agrees': agrees, 'unjudged': unjudged, 'differs': differs,
            'statuses': statuses or {'agrees': agrees}}


class JudgeTests(unittest.TestCase):

    def test_clean_script(self):
        record = acceptance.judge('script/a.lua', verification('script/a.lua'),
                                  {'record_exact': 5}, {}, [])
        self.assertEqual(record['verdict'], 'accepted_clean')
        self.assertEqual(record['blocked'], [])

    def test_difference_blocks(self):
        record = acceptance.judge(
            'script/a.lua',
            verification('script/a.lua', agrees=9, differs=1,
                         statuses={'agrees': 9, 'expr_text_differs': 1}),
            {'record_exact': 5}, {}, [])
        self.assertEqual(record['verdict'], 'blocked')
        self.assertEqual(record['blocked'][0]['code'], 'differs')

    def test_unjudged_is_not_acceptance(self):
        record = acceptance.judge(
            'script/a.lua',
            verification('script/a.lua', agrees=8, unjudged=2,
                         statuses={'agrees': 8, 'receiver_grounded_only': 2}),
            {'record_exact': 5}, {}, [])
        self.assertEqual(record['verdict'], 'accepted_unverified')
        self.assertEqual(record['unverified'][0]['code'],
                         'receiver_grounded_only')

    def test_effect_key_gap_blocks(self):
        record = acceptance.judge(
            'script/a.lua', verification('script/a.lua'),
            {'record_exact': 4, 'no_record': 1},
            {'effect_key_without_records': 1}, [])
        self.assertEqual(record['verdict'], 'blocked')
        self.assertEqual(record['blocked'][0]['code'], 'instance_no_record')

    def test_script_level_no_record_is_a_pending_ruling(self):
        """O-FIDELITY 的 /source 实例没有记录：待裁定，不算缺陷。"""
        record = acceptance.judge(
            'script/a.lua', verification('script/a.lua'),
            {'record_exact': 4, 'no_record': 1},
            {'script_level_no_instance_record': 1}, [])
        self.assertEqual(record['verdict'], 'accepted_clean')
        self.assertEqual(len(record['pending_rulings']), 1)
        self.assertIn('O-FIDELITY', json.dumps(record['pending_rulings']))

    def test_structure_only_instances_are_a_pending_ruling(self):
        """只有结构原子覆盖的实例：不算缺陷，但必须作为待裁定项出现。"""
        record = acceptance.judge(
            'script/a.lua', verification('script/a.lua'),
            {'record_exact': 4, 'record_same_ptr': 3, 'structure_only': 2},
            {}, [])
        self.assertEqual(record['verdict'], 'accepted_clean')
        notes = [item.get('note') for item in record['pending_rulings']]
        self.assertTrue(any('Q-CONTRACT-DOMAIN' in str(note) for note in notes))
        counts = [item['count'] for item in record['pending_rulings']
                  if 'Q-CONTRACT-DOMAIN' in str(item.get('note'))]
        self.assertEqual(counts, [2])

    def test_creation_and_hint_sites_are_not_gaps(self):
        """创建/注册/装配位点已有对应义务记录，hint 待裁定 → 都不算真实缺口。"""
        coverage = {'by_obligation': {'O-DEP': {
            'sites': 10, 'recorded': 6,
            'unrecorded_with_contract_endpoint': 4,
            'unrecorded_by_kind': {'creation': 3, 'hint': 1},
            'unrecorded_sample': ['f#1']}}}
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / 'coverage.jsonl'
            path.write_text(json.dumps(dict(coverage, path='script/a.lua')) + '\n',
                            encoding='utf-8')
            gaps, pending = acceptance.coverage_gaps(path)
        self.assertEqual(gaps, {})
        self.assertEqual(pending['script/a.lua'][0]['covered_or_pending'], 4)

    def test_pure_read_sites_block(self):
        coverage = {'by_obligation': {'O-DEP': {
            'sites': 10, 'recorded': 8,
            'unrecorded_with_contract_endpoint': 2,
            'unrecorded_by_kind': {'dependency_read': 2},
            'unrecorded_sample': ['f#3']}}}
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / 'coverage.jsonl'
            path.write_text(json.dumps(dict(coverage, path='script/a.lua')) + '\n',
                            encoding='utf-8')
            gaps, pending = acceptance.coverage_gaps(path)
        self.assertEqual(gaps['script/a.lua'][0]['unrecorded_with_contract_endpoint'], 2)
        self.assertEqual(pending, {})


class RunTests(unittest.TestCase):

    def test_end_to_end_counts(self):
        rows = {
            'script/a.lua': verification('script/a.lua'),
            'script/b.lua': verification('script/b.lua', agrees=3, differs=1,
                                         statuses={'agrees': 3, 'rule_unchecked': 0,
                                                   'expr_text_differs': 1}),
        }
        instances = [
            {'path': 'script/a.lua', 'verdict': 'record_exact', 'reason': None},
            {'path': 'script/a.lua', 'verdict': 'no_record',
             'reason': 'script_level_no_instance_record'},
            {'path': 'script/b.lua', 'verdict': 'record_exact', 'reason': None}]
        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            run = tmp / 'run'
            run.mkdir()
            (run / 'per_script.jsonl').write_text(
                '\n'.join(json.dumps(row) for row in rows.values()) + '\n',
                encoding='utf-8')
            (run / 'coverage.jsonl').write_text('', encoding='utf-8')
            ledger = tmp / 'instances.jsonl'
            ledger.write_text('\n'.join(json.dumps(row) for row in instances) + '\n',
                              encoding='utf-8')
            result = acceptance.run(tmp / 'delivery', run, ledger, tmp / 'out')
            lines = (tmp / 'out' / 'scripts.jsonl').read_text(
                encoding='utf-8').splitlines()
        self.assertEqual(result['verdicts'],
                         {'accepted_clean': 1, 'blocked': 1})
        self.assertEqual(len(lines), 2)


if __name__ == '__main__':
    unittest.main()
