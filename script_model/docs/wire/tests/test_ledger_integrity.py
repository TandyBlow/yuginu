# -*- coding: utf-8 -*-
"""总账一致性：id 形态/唯一、义务/状态/gap、分组计数与 backlog 对齐。"""
import json
import pathlib
import sys
import tempfile
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import ledger_integrity as integrity  # noqa: E402

BACKLOG = {'items': [{'id': 'G-x', 'obligation': 'O-X', 'call_sites': 2,
                      'cards': 1}]}


def entry(ident, status='gap', gap='G-x', obligation='O-X'):
    return {'id': ident, 'obligation': obligation, 'status': status,
            'gap_id': gap}


def run(entries):
    with tempfile.TemporaryDirectory() as root:
        root = pathlib.Path(root)
        backlog = root / 'backlog.json'
        backlog.write_text(json.dumps(BACKLOG), encoding='utf-8')
        ledger = root / 'ledger.jsonl'
        with ledger.open('w', encoding='utf-8') as stream:
            rows = [{'path': 'p', 'ptr': f'/n{i}', 'translation': [item]}
                    for i, item in enumerate(entries)]
            for row in rows:
                stream.write(json.dumps(row) + '\n')
        out = root / 'out'
        return integrity.run(ledger, backlog, out)['totals']


CLEAN = [entry('p#/n0#O-X'), entry('p#/n1#O-X#role')]


class LedgerTests(unittest.TestCase):

    def test_clean(self):
        totals = run(CLEAN)
        self.assertEqual(totals['entries'], 2)
        self.assertEqual(totals['id_with_role'], 1)
        for key in ('C23_id_format', 'C23_id_duplicate', 'C23_gap_id',
                    'C23_group_count', 'C23_group_cards'):
            self.assertNotIn(key, totals)

    def test_duplicate_id(self):
        self.assertEqual(run([CLEAN[0], CLEAN[0]])['C23_id_duplicate'], 1)

    def test_bad_format(self):
        self.assertEqual(run([entry('wrong'), CLEAN[1]])['C23_id_format'], 1)

    def test_unknown_gap(self):
        self.assertEqual(run([entry('p#/n0#O-X', gap='G-y'), CLEAN[1]])
                         ['C23_gap_id'], 1)

    def test_closed_with_gap(self):
        totals = run([entry('p#/n0#O-X', status='translated'), CLEAN[1]])
        self.assertEqual(totals['C23_closed_with_gap'], 1)

    def test_group_count_mismatch(self):
        self.assertEqual(run([CLEAN[0]])['C23_group_count'], 1)


if __name__ == '__main__':
    unittest.main()
