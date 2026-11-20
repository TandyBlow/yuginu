# -*- coding: utf-8 -*-
"""实参分类：字符串/ nil 字面量按合同 lit 表示；未建模写法保持未判。"""
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import correspondence_map  # noqa: E402
from slice_stage.correspondence_source import classify_arg  # noqa: E402

CONSTS = frozenset()


class ClassifyTests(unittest.TestCase):

    def test_string(self):
        node = {'kind': 'string', 'text': '"Equal"'}
        self.assertEqual(classify_arg(node, CONSTS),
                         {'value_kind': 'lit', 'literal': 'Equal'})

    def test_nil(self):
        node = {'kind': 'literal', 'value': 'nil'}
        self.assertEqual(classify_arg(node, CONSTS),
                         {'value_kind': 'lit', 'literal': None})

    def test_escape_unjudged(self):
        node = {'kind': 'string', 'text': '"a\\nb"'}
        self.assertIsNone(classify_arg(node, CONSTS)['value_kind'])

    def test_mapped_call(self):
        mapped = correspondence_map.map_tree(
            'function f()\n Duel.X("Equal",nil,true)\nend\n', CONSTS)
        args = mapped['calls'][0]['args']
        self.assertEqual([arg['value_kind'] for arg in args],
                         ['lit', 'lit', 'lit'])
        self.assertEqual([arg['literal'] for arg in args],
                         ['Equal', None, True])


if __name__ == '__main__':
    unittest.main()
