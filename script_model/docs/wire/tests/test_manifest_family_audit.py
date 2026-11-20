# -*- coding: utf-8 -*-
"""manifest by_family：逐卡逐族计数对账。"""
import json
import pathlib
import sys
import tempfile
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import manifest_family_audit as audit  # noqa: E402


def build(root, by_family, obligations):
    root = pathlib.Path(root)
    records = root / 'records'
    records.mkdir(parents=True)
    (root / 'manifest.jsonl').write_text(json.dumps({
        'path': 'script/c1.lua', 'by_family': by_family}) + '\n',
        encoding='utf-8')
    (records / 'c1.lua.jsonl').write_text(
        '\n'.join(json.dumps({'obligation': item})
                  for item in obligations) + '\n', encoding='utf-8')
    return root


class ManifestAuditTests(unittest.TestCase):

    def test_match(self):
        with tempfile.TemporaryDirectory() as root:
            delivery = build(root, {'O-DEP': 2, 'O-IDENT': 1},
                             ['O-DEP', 'O-DEP', 'O-IDENT'])
            totals = audit.run(delivery, pathlib.Path(root) / 'o')['totals']
        self.assertEqual(totals.get('mismatch_cards', 0), 0, dict(totals))
        self.assertEqual(totals['families_checked'], 2)

    def test_mismatch(self):
        with tempfile.TemporaryDirectory() as root:
            delivery = build(root, {'O-DEP': 2, 'O-IDENT': 1},
                             ['O-DEP', 'O-DEP', 'O-DEP'])
            payload = audit.run(delivery, pathlib.Path(root) / 'o')
        self.assertEqual(payload['totals']['mismatch_cards'], 1)
        self.assertEqual(payload['totals']['mismatch_families'], 2)
        self.assertEqual(payload['mismatches'][0]['diff'],
                         {'O-DEP': (2, 3), 'O-IDENT': (1, 0)})


if __name__ == '__main__':
    unittest.main()
