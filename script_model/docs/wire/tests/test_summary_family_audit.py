# -*- coding: utf-8 -*-
"""summary by_family：与 manifest、账本 open 计数、算术三面对账。"""
import json
import pathlib
import sys
import tempfile
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import summary_family_audit as audit  # noqa: E402


def build(root, summary, manifest, ledger):
    root = pathlib.Path(root)
    (root / 'summary.json').write_text(json.dumps({'by_family': summary}),
                                       encoding='utf-8')
    (root / 'manifest.jsonl').write_text(
        '\n'.join(json.dumps({'by_family': row}) for row in manifest) + '\n',
        encoding='utf-8')
    (root / 'ledger.jsonl').write_text(
        '\n'.join(json.dumps({'translation': [
            {'obligation': obligation, 'status': status} for obligation, status
            in items]}) for items in ledger) + '\n', encoding='utf-8')
    return root


SUMMARY = {'O-DEP': {'claimed': 2, 'unclaimed': 1, 'total': 3}}
MANIFEST = [{'O-DEP': 1}, {'O-DEP': 1}]
LEDGER = [[('O-DEP', 'gap'), ('O-DEP', 'unproven'), ('O-DEP', 'gap'),
           ('O-DEP', 'translated')]]


class SummaryAuditTests(unittest.TestCase):

    def test_clean(self):
        with tempfile.TemporaryDirectory() as root:
            base = build(root, SUMMARY, MANIFEST, LEDGER)
            totals = audit.run(base, base / 'ledger.jsonl',
                               pathlib.Path(root) / 'o')['totals']
        for key in ('claimed_mismatch', 'total_mismatch',
                    'arithmetic_mismatch'):
            self.assertEqual(totals.get(key, 0), 0, dict(totals))

    def test_mismatch(self):
        summary = {'O-DEP': {'claimed': 3, 'unclaimed': 1, 'total': 3}}
        with tempfile.TemporaryDirectory() as root:
            base = build(root, summary, MANIFEST, LEDGER)
            totals = audit.run(base, base / 'ledger.jsonl',
                               pathlib.Path(root) / 'o')['totals']
        self.assertEqual(totals['claimed_mismatch'], 1)
        self.assertEqual(totals['arithmetic_mismatch'], 1)
        self.assertEqual(totals.get('total_mismatch', 0), 0)


if __name__ == '__main__':
    unittest.main()
