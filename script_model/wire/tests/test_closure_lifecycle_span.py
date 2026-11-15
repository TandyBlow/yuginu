# -*- coding: utf-8 -*-
"""生命周期创建点归属测试：同形创建表达式必须按 span 消歧。

背景：多张卡把多个效果都写成 `local eN=Effect.CreateEffect(c)`，节点完全
相同；只按节点相等匹配会把无 scope 的 `/effects/N` 行认到别的函数里（实测
`script/c10000010.lua` 的 e1 会被误认到 `atkop`）。span 一致才算同一创建点。
"""
import unittest

from .. import closure_inputs, closure_lifecycle, closure_pool, closure_v2


class CreationOwnerTests(unittest.TestCase):
    def setUp(self):
        self.case = 'script/c10000010.lua'
        for path, rows in closure_pool._ledger_groups({self.case}):
            self.index = {(row['path'], row['ptr']): row for row in rows}

    def _owner(self, effect_index):
        node = closure_v2.try_node(self.case, f'/effects/{effect_index}')
        return closure_lifecycle._fn_of_creation(
            self.case, node.get('creation'), self.index, node.get('span'))

    def test_top_level_creation_stays_in_initial_effect(self):
        self.assertEqual(self._owner(0), 'c10000010.initial_effect')

    def test_nested_creation_keeps_its_own_function(self):
        self.assertEqual(self._owner(7), 'c10000010.atkop')

    def test_missing_span_keeps_single_candidate_fallback(self):
        node = closure_v2.try_node(self.case, '/effects/7')
        self.assertEqual(closure_lifecycle._fn_of_creation(
            self.case, node.get('creation'), self.index), 'c10000010.atkop')

    def test_unknown_creation_has_no_owner(self):
        self.assertIsNone(closure_lifecycle._fn_of_creation(
            self.case, {'node': 'Call', 'callee': {}, 'args': []},
            self.index, 4))


class SpanShapeTests(unittest.TestCase):
    case = 'script/c10000010.lua'

    def test_effect_span_matches_ledger_row_span(self):
        doc = closure_v2.doc(self.case)
        creation_spans = {row.get('span') for row in
                          SpanShapeTests.index.values()
                          if (row.get('callee') or {}).get('method') ==
                          'CreateEffect'}
        for effect in doc.get('effects', [])[:7]:
            self.assertIn(effect.get('span'), creation_spans)

    @classmethod
    def setUpClass(cls):
        case = 'script/c10000010.lua'
        cls.index = {}
        for path, rows in closure_pool._ledger_groups({case}):
            cls.index = {(row['path'], row['ptr']): row for row in rows}


if __name__ == '__main__':
    unittest.main()
