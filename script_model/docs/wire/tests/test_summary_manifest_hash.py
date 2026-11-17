# -*- coding: utf-8 -*-
"""summary.manifest_sha256：文件 SHA 与无换行逐行 SHA 两种约定。"""
import hashlib
import json
import pathlib
import sys
import tempfile
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import summary_manifest_hash as audit  # noqa: E402

ROWS = [{'path': 'script/c1.lua', 'records': 1},
        {'path': 'script/c2.lua', 'records': 2}]


def build(root, claimed):
    root = pathlib.Path(root)
    lines = [json.dumps(row, ensure_ascii=False, sort_keys=True) for row in ROWS]
    (root / 'manifest.jsonl').write_text('\n'.join(lines) + '\n',
                                         encoding='utf-8')
    concat = ''.join(lines)
    summary = {'manifest_sha256': claimed,
               'totals': {'claimed': 3, 'records': 3, 'unclaimed': 1,
                          'instances': 4}}
    (root / 'summary.json').write_text(json.dumps(summary), encoding='utf-8')
    return root, hashlib.sha256(concat.encode()).hexdigest()


class ManifestHashTests(unittest.TestCase):

    def test_concat_convention(self):
        with tempfile.TemporaryDirectory() as root:
            base, concat = build(root, 'placeholder')
            data = json.loads((base / 'summary.json').read_text('utf-8'))
            data['manifest_sha256'] = concat
            (base / 'summary.json').write_text(json.dumps(data), encoding='utf-8')
            payload = audit.run(base, pathlib.Path(root) / 'o')
        self.assertTrue(payload['matches_concat_lines'])
        self.assertFalse(payload['matches_file'])
        self.assertTrue(payload['arithmetic_ok'])

    def test_file_convention(self):
        with tempfile.TemporaryDirectory() as root:
            root = pathlib.Path(root)
            lines = [json.dumps(row, ensure_ascii=False, sort_keys=True)
                     for row in ROWS]
            (root / 'manifest.jsonl').write_text('\n'.join(lines) + '\n',
                                                 encoding='utf-8')
            file_sha = hashlib.sha256(
                (root / 'manifest.jsonl').read_bytes()).hexdigest()
            summary = {'manifest_sha256': file_sha,
                       'totals': {'claimed': 3, 'records': 3, 'unclaimed': 1,
                                  'instances': 4}}
            (root / 'summary.json').write_text(json.dumps(summary),
                                               encoding='utf-8')
            payload = audit.run(root, root / 'o')
        self.assertTrue(payload['matches_file'])
        self.assertFalse(payload['matches_concat_lines'])


if __name__ == '__main__':
    unittest.main()
