# -*- coding: utf-8 -*-
"""struct child_keys：schema required 字段的子集检查。"""
import json
import pathlib
import sys
import tempfile
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import struct_child_keys_audit as audit  # noqa: E402

SCHEMA = {'$defs': {
    'ForNumStep': {'properties': {'node': {}, 'span': {}, 'var': {},
                                  'start': {}, 'stop': {}, 'body': {}},
                   'required': ['node', 'var', 'start', 'stop', 'body']},
    'Call': {'properties': {'node': {}, 'callee': {}, 'args': {}},
             'required': ['node', 'callee', 'args']}}}


def build(root, kinds):
    root = pathlib.Path(root)
    records = root / 'delivery' / 'records'
    records.mkdir(parents=True)
    lines = [json.dumps({'id': str(index),
                         'representations': [{
                             'kind': 'struct_slot',
                             'payload': {'node_kind': kind,
                                         'child_keys': keys}}]})
             for index, (kind, keys) in enumerate(kinds)]
    (records / 'c1.lua.jsonl').write_text('\n'.join(lines) + '\n',
                                          encoding='utf-8')
    schema = root / 'schema.json'
    schema.write_text(json.dumps(SCHEMA), encoding='utf-8')
    return root / 'delivery', schema


class ChildKeysTests(unittest.TestCase):

    def test_missing_and_extra(self):
        with tempfile.TemporaryDirectory() as root:
            delivery, schema = build(root, [
                ('ForNumStep', ['body']),
                ('Call', ['callee', 'args']),
                ('Call', ['callee', 'args', 'foo'])])
            payload = audit.run(delivery, schema, pathlib.Path(root) / 'o')
        self.assertEqual(payload['totals']['rows'], 3, payload['totals'])
        self.assertEqual(payload['missing_by_kind'], {'ForNumStep': 1})
        self.assertEqual(payload['missing_fields'],
                         {'var': 1, 'start': 1, 'stop': 1})
        self.assertEqual(payload['extra_fields'], {'foo': 1})


if __name__ == '__main__':
    unittest.main()
