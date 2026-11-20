# -*- coding: utf-8 -*-
"""manifest 覆盖与源 SHA：缺失/多余/摘要不符。"""
import hashlib
import json
import pathlib
import sys
import tempfile
import unittest
import zipfile

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import manifest_source_audit as audit  # noqa: E402

SRC = 'function f() end\n'
PATH = 'script/c1.lua'


def build(root, rows, extra=None):
    root = pathlib.Path(root)
    archive = root / 's.zip'
    with zipfile.ZipFile(archive, 'w') as out:
        out.writestr(PATH, SRC)
        if extra:
            out.writestr(extra, '')
    delivery = root / 'delivery'
    delivery.mkdir()
    (delivery / 'manifest.jsonl').write_text(
        '\n'.join(json.dumps(row) for row in rows) + '\n', encoding='utf-8')
    return archive, delivery


class ManifestSourceTests(unittest.TestCase):

    def test_clean(self):
        sha = hashlib.sha256(SRC.encode()).hexdigest()
        with tempfile.TemporaryDirectory() as root:
            archive, delivery = build(
                root, [{'path': PATH, 'script_sha256': sha}])
            totals = audit.run(delivery, archive,
                               pathlib.Path(root) / 'o')['totals']
        self.assertEqual(totals.get('sha_mismatch', 0), 0, dict(totals))
        self.assertEqual(totals.get('missing_from_manifest', 0), 0)

    def test_bad(self):
        with tempfile.TemporaryDirectory() as root:
            archive, delivery = build(
                root, [{'path': PATH, 'script_sha256': '0' * 64}],
                extra='script/c2.lua')
            totals = audit.run(delivery, archive,
                               pathlib.Path(root) / 'o')['totals']
        self.assertEqual(totals['sha_mismatch'], 1)
        self.assertEqual(totals['missing_from_manifest'], 1)


if __name__ == '__main__':
    unittest.main()
