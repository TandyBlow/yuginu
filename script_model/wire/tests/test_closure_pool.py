# -*- coding: utf-8 -*-
"""closure_pool 预览驱动器回归：与试点产物在试点卡上的一致性。"""
import json
import pathlib
import shutil
import unittest

from .. import closure_pool

WORK = pathlib.Path(__file__).resolve().parents[2] / '_out/closure_tests/pool'
PILOT = pathlib.Path(__file__).resolve().parents[2] / '_out/closure_pilot_p1'
CARDS = ['script/c11125718.lua', 'script/c18724123.lua', 'script/c64342551.lua',
         'script/c26439287.lua', 'script/c68018709.lua', 'script/c18325492.lua',
         'script/c64892035.lua', 'script/c16229315.lua']
DOMAIN = 'script/utility.lua'


def _jsonl(path):
    return [json.loads(line) for line in path.read_text(
        encoding='utf-8').splitlines() if line]


class PoolPreviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        shutil.rmtree(WORK, ignore_errors=True)
        cls.summary = closure_pool.preview(str(WORK), set(CARDS) | {DOMAIN},
                                          detail=True)
        cls.rows = {row['path']: row
                    for row in _jsonl(WORK / 'pool_preview.jsonl')}

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(WORK, ignore_errors=True)

    def test_scope_is_the_requested_scripts(self):
        self.assertEqual(self.summary['scripts'], 9)
        self.assertEqual(set(self.rows), set(CARDS) | {DOMAIN})

    def test_no_instance_fails_with_a_driver_error(self):
        for path, row in self.rows.items():
            with self.subTest(path=path):
                self.assertIsNone(row['error'])

    def test_pilot_cards_claim_everything_but_fidelity(self):
        """试点卡上：除 O-FIDELITY 外的每个开放实例都被同一批构造器认领。"""
        for path in CARDS:
            row = self.rows[path]
            with self.subTest(path=path):
                self.assertEqual(row['unclaimed'], 1)
                self.assertEqual(row['unclaimed_samples'].keys(), {'O-FIDELITY'})

    def test_pilot_claims_are_exactly_the_preview_claims(self):
        """试点卡的认领面 = 预览认领面 + 1 条 O-FIDELITY（预览不重算保真）。"""
        per_card = {}
        for record in _jsonl(PILOT / 'closure_records.jsonl'):
            per_card.setdefault(record['id'].split('#')[0], 0)
            per_card[record['id'].split('#')[0]] += 1
        for path in CARDS:
            with self.subTest(path=path):
                self.assertEqual(per_card[path], self.rows[path]['claimed'] + 1)
        self.assertLessEqual(per_card[DOMAIN], self.rows[DOMAIN]['claimed'])

    def test_preview_claims_are_the_committed_ids(self):
        for path, row in self.rows.items():
            with self.subTest(path=path):
                self.assertEqual(len(row['claimed_ids']), row['claimed'])
                self.assertEqual(len(set(row['claimed_ids'])), row['claimed'])


if __name__ == '__main__':
    unittest.main()
