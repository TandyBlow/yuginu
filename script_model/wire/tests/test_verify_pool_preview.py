# -*- coding: utf-8 -*-
"""verify_pool_preview 自测：正控制通过，四类篡改必须报红。"""
import hashlib
import json
import pathlib
import sys
import tempfile
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[2] / 'docs/wire'
sys.path.insert(0, str(DOCS))

import verify_pool_preview as verifier  # noqa: E402


def _ledger_row(path, ptr, obligations):
    return {'path': path, 'ptr': ptr,
            'translation': [{'id': f'{path}#{ptr}#{ob}', 'obligation': ob,
                             'status': 'gap', 'gap_id': 'G-x'}
                            for ob in obligations]}


class PoolPreviewVerifierTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        ledger = self.root / 'ledger.jsonl'
        rows = [_ledger_row('script/c1.lua', '/functions/f/body/body/0',
                            ('O-DEP', 'O-IDENT')),
                _ledger_row('script/c1.lua', '/functions/f/body/body/1',
                            ('O-DEP',))]
        ledger.write_text('\n'.join(json.dumps(r) for r in rows) + '\n',
                          encoding='utf-8')
        (self.root / 'artifact_manifest.json').write_text(json.dumps(
            {'node_ledger.jsonl': hashlib.sha256(
                ledger.read_bytes()).hexdigest()}), encoding='utf-8')
        self.out = self.root / 'preview'
        self.out.mkdir()
        self.card = {'path': 'script/c1.lua', 'instances_total': 3,
                     'claimed': 2, 'unclaimed': 1,
                     'by_family': {'O-DEP': {'total': 2, 'claimed': 1,
                                             'unclaimed': 1},
                                   'O-IDENT': {'total': 1, 'claimed': 1,
                                               'unclaimed': 0}},
                     'unclaimed_samples': {'O-DEP': [
                         'script/c1.lua#/functions/f/body/body/1#O-DEP']},
                     'error': None}
        self.summary = {'schema': 'closure-pool-preview-v1', 'scripts': 1,
                        'instances_total': 3, 'claimed': 2, 'unclaimed': 1}
        self._write()
        verifier.LEDGER = (ledger,)

    def tearDown(self):
        self.tmp.cleanup()

    def _write(self):
        (self.out / 'pool_preview.jsonl').write_text(
            json.dumps(self.card) + '\n', encoding='utf-8')
        (self.out / 'pool_preview.json').write_text(
            json.dumps(self.summary), encoding='utf-8')

    def test_positive_control(self):
        self.assertEqual(verifier.main([str(self.out)]), 0)

    def test_total_mismatch_rejected(self):
        self.card['instances_total'] = 4
        self._write()
        self.assertEqual(verifier.main([str(self.out)]), 1)

    def test_family_total_mismatch_rejected(self):
        self.card['by_family']['O-IDENT']['total'] = 2
        self._write()
        self.assertEqual(verifier.main([str(self.out)]), 1)

    def test_forged_sample_key_rejected(self):
        self.card['unclaimed_samples']['O-DEP'] = [
            'script/c1.lua#/functions/f/body/body/0#O-IDENT']
        self._write()
        self.assertEqual(verifier.main([str(self.out)]), 1)

    def test_driver_error_rejected(self):
        self.card['error'] = 'ValueError: boom'
        self._write()
        self.assertEqual(verifier.main([str(self.out)]), 1)

    def test_missing_summary_drift_rejected(self):
        self.summary['claimed'] = 3
        self._write()
        self.assertEqual(verifier.main([str(self.out)]), 1)


if __name__ == '__main__':
    unittest.main()
