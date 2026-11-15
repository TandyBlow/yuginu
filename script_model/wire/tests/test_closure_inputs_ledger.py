# -*- coding: utf-8 -*-
"""closure_inputs.resolve_ledger：冻结总账按 manifest SHA 定位，缺件/漂移拒收。"""
import hashlib
import json
import pathlib
import tempfile
import unittest

from .. import closure_inputs


class ResolveLedgerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        (self.root / 'declared').mkdir()
        (self.root / 'mirror').mkdir()
        self.body = b'{"path": "script/c1.lua"}\n'
        sha = hashlib.sha256(self.body).hexdigest()
        (self.root / 'declared' / 'artifact_manifest.json').write_text(
            json.dumps({'node_ledger.jsonl': sha}), encoding='utf-8')
        self.declared = self.root / 'declared' / 'node_ledger.jsonl'
        self.mirror = self.root / 'mirror' / 'node_ledger.jsonl'

    def tearDown(self):
        self.tmp.cleanup()

    def _resolve(self):
        return closure_inputs.resolve_ledger(
            candidates=(self.declared, self.mirror),
            pin_sha=hashlib.sha256(self.body).hexdigest())

    def test_declared_path_preferred(self):
        self.declared.write_bytes(self.body)
        self.mirror.write_bytes(self.body)
        self.assertEqual(self._resolve(), self.declared)

    def test_mirror_accepted_when_declared_absent(self):
        self.mirror.write_bytes(self.body)
        self.assertEqual(self._resolve(), self.mirror)

    def test_sha_mismatch_rejected(self):
        self.declared.write_bytes(self.body + b'#tamper\n')
        self.mirror.write_bytes(self.body)
        self.assertEqual(self._resolve(), self.mirror)
        self.mirror.write_bytes(b'{"path": "script/c2.lua"}\n')
        with self.assertRaises(ValueError) as caught:
            self._resolve()
        self.assertIn('ledger_artifact_missing', str(caught.exception))
        self.assertIn('sha_mismatch', str(caught.exception))

    def test_absent_rejected(self):
        with self.assertRaises(ValueError) as caught:
            self._resolve()
        self.assertIn('absent', str(caught.exception))


if __name__ == '__main__':
    unittest.main()
