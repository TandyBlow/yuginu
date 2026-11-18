# -*- coding: utf-8 -*-
"""结构载荷 name：Call/Invoke 行与账本被调名对账。"""
import json
import pathlib
import sys
import tempfile
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import struct_call_names as audit  # noqa: E402

PATH = 'script/c1.lua'
ROWS = [
    {'path': PATH, 'ptr': '/functions/f/body/body/0/expr',
     'node_kind': 'Invoke', 'callee': {'method': 'SetCode'}},
    {'path': PATH, 'ptr': '/functions/f/body/body/1/expr',
     'node_kind': 'Call', 'callee': {'name': 'AddCode'}},
]


def build(root, payloads):
    root = pathlib.Path(root)
    records = root / 'delivery' / 'records'
    records.mkdir(parents=True)
    lines = []
    for ptr, payload in zip([row['ptr'] for row in ROWS], payloads):
        lines.append(json.dumps({
            'evidence': {'source_ptr': ptr},
            'representations': [{'kind': 'struct_slot',
                                 'payload': payload}]}))
    (records / 'c1.lua.jsonl').write_text('\n'.join(lines) + '\n',
                                          encoding='utf-8')
    ledger = root / 'ledger.jsonl'
    ledger.write_text('\n'.join(json.dumps(row) for row in ROWS) + '\n',
                      encoding='utf-8')
    return root / 'delivery', ledger


class StructNameTests(unittest.TestCase):

    def test_match(self):
        with tempfile.TemporaryDirectory() as root:
            delivery, ledger = build(root, [
                {'name': 'SetCode', 'literal': None, 'const_ref': None,
                 'op': None},
                {'name': 'AddCode', 'literal': None, 'const_ref': None,
                 'op': None}])
            totals = audit.run(delivery, ledger,
                               pathlib.Path(root) / 'o')['totals']
        self.assertEqual(totals['rows'], 2, dict(totals))
        self.assertEqual(totals.get('name_mismatch', 0), 0)

    def test_mismatch(self):
        with tempfile.TemporaryDirectory() as root:
            delivery, ledger = build(root, [
                {'name': 'Wrong', 'literal': None, 'const_ref': None,
                 'op': None},
                {'name': 'AddCode', 'literal': 'x', 'const_ref': None,
                 'op': None}])
            totals = audit.run(delivery, ledger,
                               pathlib.Path(root) / 'o')['totals']
        self.assertEqual(totals['name_mismatch'], 1)
        self.assertEqual(totals['nonnull_literal'], 1)


if __name__ == '__main__':
    unittest.main()
