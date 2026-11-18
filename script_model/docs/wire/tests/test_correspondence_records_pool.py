# -*- coding: utf-8 -*-
"""全池记录→账本反向覆盖：匹配/错配/无行/重复四类。"""
import json
import pathlib
import sys
import tempfile
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import correspondence_records_pool as audit  # noqa: E402

PATH = 'script/c1.lua'
PTR = '/functions/c1.f/body/body/1/expr'


def _id(obligation):
    return f'{PATH}#{PTR}#{obligation}'


def _record(obligation, ptr=PTR):
    return {'id': _id(obligation), 'obligation': obligation,
            'evidence': {'source_ptr': ptr, 'source_sha256': '0' * 64}}


class RecordsPoolTests(unittest.TestCase):

    def test_four_outcomes(self):
        with tempfile.TemporaryDirectory() as root:
            root = pathlib.Path(root)
            ledger = root / 'ledger.jsonl'
            ledger.write_text(json.dumps({
                'path': PATH, 'ptr': PTR,
                'translation': [
                    {'id': _id('O-REPR-STRUCT'),
                     'obligation': 'O-REPR-STRUCT'},
                    {'id': _id('O-DEP'), 'obligation': 'O-DEP'}]}) + '\n',
                encoding='utf-8')
            records = root / 'delivery' / 'records'
            records.mkdir(parents=True)
            lines = [
                _record('O-REPR-STRUCT'),
                _record('O-DEP', '/FORGED'),
                {'id': f'{PATH}#/FORGED#O-DEP', 'obligation': 'O-DEP',
                 'evidence': {'source_ptr': '/FORGED'}},
                _record('O-REPR-STRUCT'),
            ]
            (records / 'c1.lua.jsonl').write_text(
                '\n'.join(json.dumps(line) for line in lines) + '\n',
                encoding='utf-8')
            summary = audit.run(ledger, root / 'delivery', root / 'out')
            totals = summary['totals']
            self.assertEqual(totals['records'], 4)
            self.assertEqual(totals['matched'], 1)
            self.assertEqual(totals.get('mismatched', 0), 1)
            self.assertEqual(totals.get('unmatched', 0), 1)
            self.assertEqual(totals.get('duplicate_record', 0), 1)


if __name__ == '__main__':
    unittest.main()
