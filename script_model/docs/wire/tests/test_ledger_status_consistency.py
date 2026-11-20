# -*- coding: utf-8 -*-
"""`not_applicable` 不得有 closure 记录；translated 不进 closure 是观察。"""
import json
import pathlib
import sys
import tempfile
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import ledger_status_consistency as status  # noqa: E402


def run(delivery_ids):
    with tempfile.TemporaryDirectory() as root:
        root = pathlib.Path(root)
        ledger = root / 'ledger.jsonl'
        with ledger.open('w', encoding='utf-8') as stream:
            for ident, state in (('T', 'translated'), ('N', 'not_applicable')):
                stream.write(json.dumps({
                    'path': 'p', 'ptr': '/s',
                    'translation': [{'id': ident, 'status': state,
                                     'obligation': 'O-X'}]}) + '\n')
        records = root / 'delivery' / 'records'
        records.mkdir(parents=True)
        with (records / 'p.jsonl').open('w', encoding='utf-8') as stream:
            for ident in delivery_ids:
                stream.write(json.dumps({'id': ident}) + '\n')
        out = root / 'out'
        return status.run(ledger, root / 'delivery', out)['totals']


class StatusTests(unittest.TestCase):

    def test_not_applicable_with_record_is_flagged(self):
        totals = run(['N'])
        self.assertEqual(totals['C25_not_applicable_record'], 1)

    def test_translated_in_closure_is_observation(self):
        totals = run(['T'])
        self.assertEqual(totals['translated_in_closure'], 1)
        self.assertEqual(totals['C25_not_applicable_record'], 0)

    def test_empty_delivery(self):
        totals = run([])
        self.assertEqual(totals['translated_in_closure'], 0)
        self.assertEqual(totals['C25_not_applicable_record'], 0)


if __name__ == '__main__':
    unittest.main()
