# -*- coding: utf-8 -*-
"""representation identity：键集、脚本 SHA、function 存在性。"""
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

from slice_stage import identity_object_audit as audit  # noqa: E402

SRC = 'function s.f(c)\n return true\nend\n'
PATH = 'script/c1.lua'
SHA = hashlib.sha256(SRC.encode()).hexdigest()


def build(root, identities):
    root = pathlib.Path(root)
    archive = root / 's.zip'
    with zipfile.ZipFile(archive, 'w') as out:
        out.writestr(PATH, SRC)
    records = root / 'delivery' / 'records'
    records.mkdir(parents=True)
    reps = [{'kind': 'struct_slot', 'identity': ident, 'payload': {}}
            for ident in identities]
    (records / 'c1.lua.jsonl').write_text(
        json.dumps({'id': 'r', 'representations': reps}) + '\n',
        encoding='utf-8')
    return archive, root / 'delivery'


class IdentityAuditTests(unittest.TestCase):

    def test_clean(self):
        with tempfile.TemporaryDirectory() as root:
            archive, delivery = build(root, [
                {'path': PATH, 'function': 's.f', 'script_sha256': SHA},
                {'path': PATH, 'function': None, 'script_sha256': SHA}])
            totals = audit.run(delivery, archive,
                               pathlib.Path(root) / 'o')['totals']
        self.assertEqual(totals['identity_object'], 2)
        for key in ('fail_keys', 'fail_sha', 'fail_function', 'fail_path'):
            self.assertEqual(totals.get(key, 0), 0, dict(totals))

    def test_bad(self):
        with tempfile.TemporaryDirectory() as root:
            archive, delivery = build(root, [
                {'path': PATH, 'function': 'nope', 'script_sha256': '0' * 64},
                {'path': 'script/missing.lua', 'function': None,
                 'script_sha256': SHA},
                {'path': PATH, 'script_sha256': SHA}])
            totals = audit.run(delivery, archive,
                               pathlib.Path(root) / 'o')['totals']
        self.assertEqual(totals['fail_function'], 1)
        self.assertEqual(totals['fail_sha'], 1)
        self.assertEqual(totals['fail_path'], 1)
        self.assertEqual(totals['fail_keys'], 1)


if __name__ == '__main__':
    unittest.main()
