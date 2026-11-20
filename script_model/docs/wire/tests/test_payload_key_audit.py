# -*- coding: utf-8 -*-
"""payload 必填键审计：必填/可选/嵌套对象/数组/union。"""
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import payload_key_audit as audit  # noqa: E402

SPEC = '{a: str, b: {c: int, d: int(opt)}, e: array<{f: str}>}'
UNION = '{a: str}|null'


class AuditTests(unittest.TestCase):

    def test_complete(self):
        ast = audit.parse(SPEC)
        errors = []
        audit.missing(ast, {'a': 'x', 'b': {'c': 1},
                            'e': [{'f': 'y'}]}, 'k', errors)
        self.assertEqual(errors, [])

    def test_missing_required(self):
        ast = audit.parse(SPEC)
        errors = []
        audit.missing(ast, {'b': {'c': 1}, 'e': [{'f': 'y'}]}, 'k', errors)
        self.assertEqual(errors, ['k.a'])

    def test_optional_and_nested(self):
        ast = audit.parse(SPEC)
        errors = []
        audit.missing(ast, {'a': 'x', 'b': {}, 'e': [{}]}, 'k', errors)
        self.assertEqual(errors, ['k.b.c', 'k.e[0].f'])

    def test_union_object(self):
        ast = audit.parse(UNION)
        errors = []
        audit.missing(ast, {'x': 1}, 'k', errors)
        self.assertEqual(errors, ['k.a'])
        errors = []
        audit.missing(ast, None, 'k', errors)
        self.assertEqual(errors, [])


if __name__ == '__main__':
    unittest.main()
