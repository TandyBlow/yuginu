# -*- coding: utf-8 -*-
"""记录键集：顶字段 8 个、evidence 3 个，恰好相等。"""
import json
import pathlib
import sys
import tempfile
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import record_keys_audit as audit  # noqa: E402


def record(**changes):
    row = {'id': 'r', 'obligation': 'O-DEP', 'claim': 'translated',
           'basis_id': None, 'representations': [], 'deps': [],
           'contract_versions': {}, 'evidence': {
               'source_ptr': '/x', 'source_sha256': 's', 'target_refs': []}}
    row.update(changes)
    return row


class RecordKeysTests(unittest.TestCase):

    def _run(self, rows):
        with tempfile.TemporaryDirectory() as root:
            root = pathlib.Path(root)
            records = root / 'records'
            records.mkdir()
            (records / 'c1.lua.jsonl').write_text(
                '\n'.join(json.dumps(row) for row in rows) + '\n',
                encoding='utf-8')
            return audit.run(root, root / 'o')['totals']

    def test_clean(self):
        totals = self._run([record()])
        self.assertEqual(totals.get('record_key_mismatch', 0), 0)
        self.assertEqual(totals.get('evidence_key_mismatch', 0), 0)

    def test_mismatch(self):
        missing = record()
        del missing['basis_id']
        extra = record()
        extra['note'] = 'x'
        bad_evidence = record()
        del bad_evidence['evidence']['target_refs']
        totals = self._run([missing, extra, bad_evidence])
        self.assertEqual(totals['record_key_mismatch'], 2)
        self.assertEqual(totals['evidence_key_mismatch'], 1)


if __name__ == '__main__':
    unittest.main()
