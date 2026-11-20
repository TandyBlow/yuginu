# -*- coding: utf-8 -*-
"""target_refs 目标函数：存在性、脚本 SHA、缺失报告。"""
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

from slice_stage import target_refs_targets as targets  # noqa: E402

SRC = 'function s.f(c)\n return true\nend\n'
PATH = 'script/c1.lua'


def build(root, key, sha):
    root = pathlib.Path(root)
    archive = root / 's.zip'
    with zipfile.ZipFile(archive, 'w') as out:
        out.writestr(PATH, SRC)
    records = root / 'delivery' / 'records'
    records.mkdir(parents=True)
    record = {'evidence': {'target_refs': [
        {'path': PATH, 'key': key, 'sha256': sha}]}}
    (records / 'c1.lua.jsonl').write_text(json.dumps(record) + '\n',
                                          encoding='utf-8')
    return archive, root / 'delivery'


class TargetRefsTargetsTests(unittest.TestCase):

    def test_existing(self):
        sha = hashlib.sha256(SRC.encode()).hexdigest()
        with tempfile.TemporaryDirectory() as root:
            archive, delivery = build(root, PATH + '#/functions/s.f', sha)
            totals = targets.run(delivery, archive, pathlib.Path(root) / 'o')[
                'totals']
        self.assertEqual(totals.get('function_absent', 0), 0, dict(totals))
        self.assertEqual(totals.get('sha_mismatch', 0), 0)

    def test_absent_and_sha(self):
        with tempfile.TemporaryDirectory() as root:
            archive, delivery = build(root, PATH + '#/functions/nope',
                                      '0' * 64)
            totals = targets.run(delivery, archive, pathlib.Path(root) / 'o')[
                'totals']
        self.assertEqual(totals['function_absent'], 1)
        self.assertEqual(totals.get('sha_mismatch', 0), 0)

    def test_sha_mismatch(self):
        with tempfile.TemporaryDirectory() as root:
            archive, delivery = build(root, PATH + '#/functions/s.f',
                                      '0' * 64)
            totals = targets.run(delivery, archive, pathlib.Path(root) / 'o')[
                'totals']
        self.assertEqual(totals['sha_mismatch'], 1)


if __name__ == '__main__':
    unittest.main()
