# -*- coding: utf-8 -*-
"""C3' 池级：调用-only 函数的语句根集合。"""
import json
import pathlib
import sys
import tempfile
import unittest
import zipfile

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import call_only_anchor_pool as pool  # noqa: E402

SRC = 'function f(c)\n c:A()\n c:B()\nend\n'
PATH = 'script/c1.lua'
ROWS = [
    {'path': PATH, 'ptr': '/functions/f/body/body/0/expr',
     'node_kind': 'Invoke'},
    {'path': PATH, 'ptr': '/functions/f/body/body/1/expr',
     'node_kind': 'Invoke'},
]


def build(root, rows):
    root = pathlib.Path(root)
    archive = root / 's.zip'
    with zipfile.ZipFile(archive, 'w') as out:
        out.writestr(PATH, SRC)
    ledger = root / 'ledger.jsonl'
    ledger.write_text('\n'.join(json.dumps(row) for row in rows) + '\n',
                      encoding='utf-8')
    return archive, ledger


class CallOnlyAnchorTests(unittest.TestCase):

    def test_anchored(self):
        with tempfile.TemporaryDirectory() as root:
            archive, ledger = build(root, ROWS)
            totals = pool.run(archive, ledger,
                              pathlib.Path(root) / 'o')['totals']
        self.assertEqual(totals['anchored_functions'], 1, dict(totals))
        self.assertEqual(totals.get('mismatch_functions', 0), 0)

    def test_missing_root(self):
        with tempfile.TemporaryDirectory() as root:
            archive, ledger = build(root, ROWS[:1])
            totals = pool.run(archive, ledger,
                              pathlib.Path(root) / 'o')['totals']
        self.assertEqual(totals['mismatch_functions'], 1)
        self.assertEqual(totals['missing_roots'], 1)

    def test_skipped_duplicate(self):
        functions, skipped = pool.functions_of(
            'function f()\n c:A()\nend\nfunction f()\n c:B()\nend\n')
        self.assertEqual(functions, {})
        self.assertEqual(skipped['duplicate'], 2)

    def test_extra_root(self):
        extra = {'path': PATH, 'ptr': '/functions/f/body/body/2/expr',
                 'node_kind': 'Invoke'}
        with tempfile.TemporaryDirectory() as root:
            archive, ledger = build(root, ROWS + [extra])
            totals = pool.run(archive, ledger,
                              pathlib.Path(root) / 'o')['totals']
        self.assertEqual(totals['mismatch_functions'], 1)
        self.assertEqual(totals['extra_roots'], 1)


if __name__ == '__main__':
    unittest.main()
