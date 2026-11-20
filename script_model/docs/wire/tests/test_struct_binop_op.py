# -*- coding: utf-8 -*-
"""BinOp 结构载荷 op：源码运算符对账。"""
import json
import pathlib
import sys
import tempfile
import unittest
import zipfile

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import correspondence_map  # noqa: E402
from slice_stage import struct_binop_op as audit  # noqa: E402

SRC = 'function f()\n local x=1+2\nend\n'
PATH = 'script/c1.lua'
PTR = '/functions/f/body/body/0/values/0'


def build(root, op):
    root = pathlib.Path(root)
    archive = root / 's.zip'
    with zipfile.ZipFile(archive, 'w') as out:
        out.writestr(PATH, SRC)
        out.writestr('script/constant.lua', '')
    records = root / 'delivery' / 'records'
    records.mkdir(parents=True)
    (records / 'c1.lua.jsonl').write_text(json.dumps({
        'id': 'r', 'evidence': {'source_ptr': PTR},
        'representations': [{'kind': 'struct_slot',
                             'payload': {'node_kind': 'BinOp', 'op': op}}]}
    ) + '\n', encoding='utf-8')
    return archive, root / 'delivery'


class BinOpTests(unittest.TestCase):

    def test_mapper_records_op(self):
        node = next(item for item in
                    correspondence_map.map_tree(SRC)['nodes']
                    if item['ptr'] == PTR)
        self.assertEqual(node['op'], '+')

    def test_match_and_mismatch(self):
        with tempfile.TemporaryDirectory() as root:
            archive, delivery = build(root, '+')
            totals = audit.run(delivery, archive,
                               pathlib.Path(root) / 'o')['totals']
            self.assertEqual(totals['rows'], 1, dict(totals))
            self.assertEqual(totals.get('op_mismatch', 0), 0)
        with tempfile.TemporaryDirectory() as root:
            archive, delivery = build(root, '-')
            totals = audit.run(delivery, archive,
                               pathlib.Path(root) / 'o')['totals']
            self.assertEqual(totals['op_mismatch'], 1)


if __name__ == '__main__':
    unittest.main()
