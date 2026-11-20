# -*- coding: utf-8 -*-
"""顶层函数锚定：语句锚、枚举锚、无锚。"""
import json
import pathlib
import sys
import tempfile
import unittest
import zipfile

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import function_anchor_pool as pool  # noqa: E402

SRC = ('function f()\n local x=1\n x:A()\nend\n'
       'function g()\n c:A()\nend\n'
       'function h()\n c:A()\nend\n')
PATH = 'script/c1.lua'
ROWS = [
    {'path': PATH, 'function': 'f', 'ptr': '/functions/f/body/body/0',
     'node_kind': 'LocalAssign'},
    {'path': PATH, 'function': 'f', 'ptr': '/functions/f/body/body/1/expr',
     'node_kind': 'Invoke'},
    {'path': PATH, 'function': 'g', 'ptr': '/functions/g/body/body/0/expr',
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


class FunctionAnchorTests(unittest.TestCase):

    def test_ways(self):
        with tempfile.TemporaryDirectory() as root:
            archive, ledger = build(root, ROWS)
            totals = pool.run(archive, ledger,
                              pathlib.Path(root) / 'o')['totals']
        self.assertEqual(totals.get('anchored_statement', 0), 1, dict(totals))
        self.assertEqual(totals.get('anchored_enum', 0), 1)
        self.assertEqual(totals.get('unanchored', 0), 1)

    def test_unknown_kind(self):
        src = 'function k()\n do end\n c:A()\nend\n'
        with tempfile.TemporaryDirectory() as root:
            root = pathlib.Path(root)
            archive = root / 's.zip'
            with zipfile.ZipFile(archive, 'w') as out:
                out.writestr(PATH, src)
            ledger = root / 'ledger.jsonl'
            ledger.write_text(
                json.dumps({'path': PATH, 'function': 'k', 'ptr': '/x',
                            'node_kind': 'LocalAssign'}) + '\n',
                encoding='utf-8')
            totals = pool.run(archive, ledger,
                              root / 'o')['totals']
        self.assertEqual(totals.get('functions_with_unknown_kind', 0), 1)
        self.assertEqual(totals.get('unanchored', 0), 1)


if __name__ == '__main__':
    unittest.main()
