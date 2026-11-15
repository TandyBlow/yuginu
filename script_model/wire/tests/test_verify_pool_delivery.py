# -*- coding: utf-8 -*-
"""verify_pool_delivery 负控制：正控制通过，六类篡改必须报红。"""
import hashlib
import json
import pathlib
import sys
import tempfile
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[2] / 'docs/wire'
sys.path.insert(0, str(DOCS))

import verify_pool_delivery as verifier  # noqa: E402
import verify_pool_delivery_io as io  # noqa: E402

VERSIONS = {'criteria': 'criteria-v4', 'primitives': 'primitives-v2',
            'fields': 'fields-v3', 'roster_sha256': 'a' * 64}


def _row(path, ptr, obligations, sha):
    return {'path': path, 'ptr': ptr, 'source_sha256': sha,
            'translation': [{'id': f'{path}#{ptr}#{ob}', 'obligation': ob,
                             'status': 'gap', 'gap_id': 'G-x'}
                            for ob in obligations]}


def _record(key, obligation, ptr, sha):
    return {'id': key, 'obligation': obligation, 'claim': 'translated',
            'basis_id': None,
            'representations': [{'kind': 'struct_slot', 'artifact': 'closure',
                                 'identity': {'path': 'script/c1.lua',
                                              'function': 'f',
                                              'script_sha256': sha},
                                 'payload': {'node_kind': 'Name'}}],
            'evidence': {'source_ptr': ptr, 'source_sha256': sha,
                         'target_refs': []},
            'deps': [], 'contract_versions': VERSIONS}


class DeliveryVerifierTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        self.sha = 'b' * 64
        rows = [_row('script/c1.lua', '/functions/f/body/0', ('O-DEP',),
                     self.sha),
                _row('script/c1.lua', '/functions/f/body/1', ('O-IDENT',),
                     self.sha)]
        self.ledger = self.root / 'node_ledger.jsonl'
        self.ledger.write_text('\n'.join(json.dumps(r) for r in rows) + '\n',
                               encoding='utf-8')
        (self.root / 'artifact_manifest.json').write_text(json.dumps(
            {'node_ledger.jsonl': hashlib.sha256(
                self.ledger.read_bytes()).hexdigest()}), encoding='utf-8')
        io.LEDGER_DIR = self.root
        self.delivery = self.root / 'delivery'
        (self.delivery / 'records').mkdir(parents=True)
        self.records = [
            _record('script/c1.lua#/functions/f/body/0#O-DEP', 'O-DEP',
                    '/functions/f/body/0', self.sha),
            _record('script/c1.lua#/functions/f/body/1#O-IDENT', 'O-IDENT',
                    '/functions/f/body/1', self.sha)]
        self._write()

    def tearDown(self):
        self.tmp.cleanup()
        io.LEDGER_DIR = pathlib.Path(io.ROOT / '_out/completeness_final')

    def _write(self):
        blob = ('\n'.join(json.dumps(r) for r in self.records) + '\n') \
            .encode('utf-8')
        (self.delivery / 'records' / 'c1.lua.jsonl').write_bytes(blob)
        line = {'path': 'script/c1.lua', 'script_sha256': self.sha,
                'records': len(self.records), 'bytes': len(blob),
                'sha256': hashlib.sha256(blob).hexdigest(),
                'by_family': {'O-DEP': 1, 'O-IDENT': 1}}
        (self.delivery / 'manifest.jsonl').write_text(
            json.dumps(line) + '\n', encoding='utf-8')
        summary = {'schema': 'closure-pool-delivery-v1', 'cards': 1,
                   'totals': {'records': len(self.records)}}
        (self.delivery / 'summary.json').write_text(json.dumps(summary),
                                                    encoding='utf-8')

    def test_positive_control(self):
        self.assertEqual(verifier.main([str(self.delivery)]), 0)

    def test_byte_tamper_rejected(self):
        path = self.delivery / 'records' / 'c1.lua.jsonl'
        path.write_bytes(path.read_bytes().replace(b'Name', b'Name '))
        self.assertEqual(verifier.main([str(self.delivery)]), 1)

    def test_invented_id_rejected(self):
        self.records[0]['id'] = 'script/c1.lua#/functions/f/body/9#O-DEP'
        self._write()
        self.assertEqual(verifier.main([str(self.delivery)]), 1)

    def test_evidence_ptr_swap_rejected(self):
        self.records[0]['evidence']['source_ptr'] = '/functions/f/body/1'
        self._write()
        self.assertEqual(verifier.main([str(self.delivery)]), 1)

    def test_payload_extra_key_rejected(self):
        self.records[0]['representations'][0]['payload']['bogus'] = 1
        self._write()
        self.assertEqual(verifier.main([str(self.delivery)]), 1)

    def test_dep_with_two_locators_rejected(self):
        self.records[0]['deps'] = [{'kind': 'instance',
                                    'key': 'script/c1.lua#/functions/f/'
                                           'body/1#O-IDENT',
                                    'domain_ref': {'domain_id': 'x'},
                                    'primitive_id': None}]
        self._write()
        self.assertEqual(verifier.main([str(self.delivery)]), 1)

    def test_manifest_count_drift_rejected(self):
        summary = {'schema': 'closure-pool-delivery-v1', 'cards': 1,
                   'totals': {'records': 3}}
        (self.delivery / 'summary.json').write_text(json.dumps(summary),
                                                    encoding='utf-8')
        self.assertEqual(verifier.main([str(self.delivery)]), 1)


if __name__ == '__main__':
    unittest.main()
