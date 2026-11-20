# -*- coding: utf-8 -*-
"""表示库 / `/source` 行核验：身份一致、缺行、partial 交叉。"""
import hashlib
import json
import pathlib
import sqlite3
import sys
import tempfile
import unittest
import zipfile

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import correspondence_artifacts as art  # noqa: E402

SOURCES = {'script/c1.lua': 'function a() end\n',
           'script/c2.lua': 'function b() end\n'}


def build(root, *, v2_status=None, drop_source=None, bad_v2_sha=None):
    root = pathlib.Path(root)
    zip_path = root / 'scripts.zip'
    with zipfile.ZipFile(zip_path, 'w') as archive:
        for path, text in SOURCES.items():
            archive.writestr(path, text)
    shas = {path: hashlib.sha256(text.encode()).hexdigest()
            for path, text in SOURCES.items()}
    ledger = root / 'ledger.jsonl'
    with ledger.open('w', encoding='utf-8') as stream:
        for path in SOURCES:
            if path == drop_source:
                continue
            stream.write(json.dumps({
                'path': path, 'ptr': '/source', 'node_kind': 'SourceRef',
                'source_sha256': shas[path], 'obligations': ['O-FIDELITY'],
                'translation': [{'id': f'{path}#/source#O-FIDELITY',
                                 'obligation': 'O-FIDELITY',
                                 'status': 'gap'}]}) + '\n')
    db = root / 'v2.sqlite3'
    conn = sqlite3.connect(db)
    conn.execute('create table v2_script (path text, sha256 text, status text,'
                 ' error text, json text)')
    for path in SOURCES:
        conn.execute('insert into v2_script values (?,?,?,?,?)', (
            path, bad_v2_sha or shas[path],
            (v2_status or {}).get(path, 'complete'), None, '{}'))
    conn.commit()
    conn.close()
    return zip_path, ledger, db


class ArtifactTests(unittest.TestCase):

    def run_check(self, **kwargs):
        with tempfile.TemporaryDirectory() as root:
            zip_path, ledger, db = build(root, **kwargs)
            out = pathlib.Path(root) / 'out'
            return art.run(zip_path, ledger, db, out)['totals']

    def test_clean(self):
        totals = self.run_check()
        self.assertEqual(totals['source_proven'], 2)
        self.assertEqual(totals['v2_rows'], 2)
        self.assertNotIn('C22_source_missing', totals)
        self.assertNotIn('C22_v2_sha_mismatch', totals)

    def test_missing_source_row(self):
        totals = self.run_check(drop_source='script/c1.lua')
        self.assertEqual(totals['C22_source_missing'], 1)

    def test_v2_sha_mismatch(self):
        totals = self.run_check(bad_v2_sha='0' * 64)
        self.assertEqual(totals['C22_v2_sha_mismatch'], 2)

    def test_partial_without_nondirect(self):
        totals = self.run_check(v2_status={'script/c1.lua': 'partial'})
        self.assertEqual(totals['C22_partial_without_nondirect'], 1)


if __name__ == '__main__':
    unittest.main()
