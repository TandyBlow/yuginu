# -*- coding: utf-8 -*-
"""语句块锚定：函数体、if 分支/orelse、while 体。"""
import json
import pathlib
import sys
import tempfile
import unittest
import zipfile

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import block_anchor_pool as pool  # noqa: E402

SRC = ('function f()\n'
       ' local x=1\n'
       ' if x then\n  x:A()\n else\n  x:B()\n end\n'
       ' while x do\n  x:C()\n end\n'
       'end\n')
PATH = 'script/c1.lua'
BASE = '/functions/f/body'
ROWS = [
    {'path': PATH, 'function': 'f', 'ptr': f'{BASE}/body/0',
     'node_kind': 'LocalAssign'},
    {'path': PATH, 'function': 'f', 'ptr': f'{BASE}/body/1',
     'node_kind': 'IfStep'},
    {'path': PATH, 'function': 'f',
     'ptr': f'{BASE}/body/1/branches/0/body/body/0/expr',
     'node_kind': 'Invoke'},
    {'path': PATH, 'function': 'f',
     'ptr': f'{BASE}/body/1/orelse/body/0/expr',
     'node_kind': 'Invoke'},
    {'path': PATH, 'function': 'f', 'ptr': f'{BASE}/body/2',
     'node_kind': 'WhileStep'},
    {'path': PATH, 'function': 'f',
     'ptr': f'{BASE}/body/2/body/body/0/expr',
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


class BlockAnchorTests(unittest.TestCase):

    def test_all_blocks(self):
        with tempfile.TemporaryDirectory() as root:
            archive, ledger = build(root, ROWS)
            totals = pool.run(archive, ledger,
                              pathlib.Path(root) / 'o')['totals']
        self.assertEqual(totals['blocks'], 4, dict(totals))
        self.assertEqual(totals.get('anchored_statement', 0), 1)
        self.assertEqual(totals.get('anchored_enum', 0), 3)
        self.assertEqual(totals.get('unanchored', 0), 0)

    def test_function_literal_body(self):
        src = ('function f()\n local g=function()\n  c:A()\n end\nend\n')
        rows = [
            {'path': PATH, 'function': 'f', 'ptr': '/functions/f/body/body/0',
             'node_kind': 'LocalAssign'},
            {'path': PATH, 'function': 'f',
             'ptr': '/functions/f/body/body/0/values/0/body/body/0/expr',
             'node_kind': 'Invoke'},
        ]
        with tempfile.TemporaryDirectory() as root:
            root = pathlib.Path(root)
            archive = root / 's.zip'
            with zipfile.ZipFile(archive, 'w') as out:
                out.writestr(PATH, src)
            ledger = root / 'ledger.jsonl'
            ledger.write_text(
                '\n'.join(json.dumps(row) for row in rows) + '\n',
                encoding='utf-8')
            totals = pool.run(archive, ledger, root / 'o')['totals']
        self.assertEqual(totals['blocks'], 2, dict(totals))
        self.assertEqual(totals.get('anchored_statement', 0), 1)
        self.assertEqual(totals.get('anchored_enum', 0), 1)

    def test_prefix_before_break(self):
        src = ('function f()\n if x then\n  x:A()\n  break\n end\nend\n')
        base = '/functions/f/body/body/0'
        rows = [
            {'path': PATH, 'function': 'f', 'ptr': '/functions/f/body/body/0',
             'node_kind': 'IfStep'},
            {'path': PATH, 'function': 'f',
             'ptr': f'{base}/branches/0/body/body/0/expr',
             'node_kind': 'Invoke'},
        ]
        with tempfile.TemporaryDirectory() as root:
            root = pathlib.Path(root)
            archive = root / 's.zip'
            with zipfile.ZipFile(archive, 'w') as out:
                out.writestr(PATH, src)
            ledger = root / 'ledger.jsonl'
            ledger.write_text(
                '\n'.join(json.dumps(row) for row in rows) + '\n',
                encoding='utf-8')
            totals = pool.run(archive, ledger, root / 'o')['totals']
        self.assertEqual(totals.get('anchored_prefix', 0), 1, dict(totals))
        self.assertEqual(totals.get('unanchored_with_call', 0), 0)

    def test_missing_nested_root(self):
        rows = [row for row in ROWS
                if 'orelse' not in row['ptr']]
        with tempfile.TemporaryDirectory() as root:
            archive, ledger = build(root, rows)
            totals = pool.run(archive, ledger,
                              pathlib.Path(root) / 'o')['totals']
        self.assertEqual(totals['unanchored'], 1)
        self.assertEqual(totals.get('anchored_enum', 0), 2)


if __name__ == '__main__':
    unittest.main()
