# -*- coding: utf-8 -*-
"""作用域感知赋值解析测试（嵌套块创建点、唯一性回退、非同形拒绝）。"""
import unittest

from .. import closure_scope, closure_v2

CASE = 'script/c10000010.lua'
NESTED_USE = ('/functions/c10000010.atkop/body/body/1/branches/0/body/'
              'body/1/expr')


class ScopeAssignmentTests(unittest.TestCase):
    def test_nested_creation_is_visible_at_use_point(self):
        ptr, value = closure_scope.assignment(CASE, NESTED_USE, 'e1')
        self.assertTrue(ptr.endswith('/branches/0/body/body/0'))
        self.assertEqual((value.get('callee') or {}).get('name'),
                         'CreateEffect')

    def test_creation_ptr_points_at_value_slot(self):
        self.assertEqual(closure_scope.creation_ptr(CASE, NESTED_USE, 'e1'),
                         NESTED_USE.rsplit('1/expr', 1)[0] +
                         '0/values/0')

    def test_top_level_creation_found_from_later_statement(self):
        self.assertEqual(
            closure_scope.creation_ptr(
                CASE, '/functions/c10000010.initial_effect/body/body/2/expr',
                'e1'),
            '/functions/c10000010.initial_effect/body/body/0/values/0')

    def test_unknown_variable_has_no_assignment(self):
        self.assertIsNone(closure_scope.assignment(CASE, NESTED_USE, 'e9'))

    def test_unique_fallback_requires_exactly_one_assignment(self):
        self.assertEqual(
            closure_scope.creation_ptr_unique(CASE,
                                              'c10000010.initial_effect',
                                              'e1'),
            '/functions/c10000010.initial_effect/body/body/0/values/0')
        self.assertEqual(
            closure_scope.creation_ptr_unique(CASE, 'c10000010.atkop', 'e1'),
            '/functions/c10000010.atkop/body/body/1/branches/0/body/body/0/'
            'values/0')
        self.assertIsNone(closure_scope.creation_ptr_unique(
            CASE, 'c10000010.atkop', 'e9'))

    def test_non_creation_assignment_is_not_a_creation_ptr(self):
        doc = closure_v2.doc(CASE)
        checked = 0
        for fname, fndef in doc['functions'].items():
            for stmt in fndef['body']['body']:
                if stmt.get('node') != 'LocalAssign':
                    continue
                value = (stmt.get('values') or [{}])[0]
                if (value.get('callee') or {}).get('name') == 'CreateEffect':
                    continue
                for target in stmt.get('targets', []):
                    checked += 1
                    self.assertIsNone(closure_scope.creation_ptr_unique(
                        CASE, fname, target.get('id')))
        self.assertTrue(checked)


if __name__ == '__main__':
    unittest.main()
