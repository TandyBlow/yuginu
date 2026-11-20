# -*- coding: utf-8 -*-
"""target_refs 键存在性：按 path 收集、账本命中、缺失报告。"""
import json
import pathlib
import sys
import tempfile
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import target_refs_existence as refs_mod  # noqa: E402


class ExistenceTests(unittest.TestCase):

    def test_collect(self):
        with tempfile.TemporaryDirectory() as root:
            root = pathlib.Path(root)
            records = root / 'records'
            records.mkdir()
            row = {'evidence': {'target_refs': [
                {'path': 'script/c1.lua', 'key': 'k1'},
                {'path': 'script/c1.lua', 'key': 'k2'},
                {'path': 'script/utility.lua', 'key': 'k9'}]}}
            (records / 'c1.lua.jsonl').write_text(json.dumps(row) + '\n',
                                                  encoding='utf-8')
            refs, totals = refs_mod.collect(root)
        self.assertEqual(totals['refs'], 3)
        self.assertEqual(dict(refs), {'script/c1.lua': {'k1', 'k2'},
                                      'script/utility.lua': {'k9'}})

    def test_shape(self):
        self.assertEqual(refs_mod.shape_of(
            'script/c1.lua#/functions/s.f', 'script/c1.lua'), 'function_root')
        self.assertEqual(refs_mod.shape_of(
            'script/c1.lua#/effects/3', 'script/c1.lua'), 'effect_row')
        self.assertEqual(refs_mod.shape_of(
            'script/c1.lua#/x#O-DEP', 'script/c1.lua'), 'instance_id')
        self.assertEqual(refs_mod.shape_of('x', 'script/c1.lua'), 'other')

    def test_missing(self):
        with tempfile.TemporaryDirectory() as root:
            ledger = pathlib.Path(root) / 'ledger.jsonl'
            rows = [
                {'path': 'script/c1.lua',
                 'translation': [{'id': 'k1'}, {'id': 'k2'}]},
                {'path': 'script/c2.lua', 'translation': [{'id': 'k3'}]},
            ]
            ledger.write_text('\n'.join(json.dumps(row) for row in rows) + '\n',
                              encoding='utf-8')
            missing = refs_mod.check(
                {'script/c1.lua': {'k1', 'nope'},
                 'script/c2.lua': {'k3'}}, ledger)
        self.assertEqual(missing, {'script/c1.lua': ['nope']})


if __name__ == '__main__':
    unittest.main()
