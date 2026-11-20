# -*- coding: utf-8 -*-
"""IR-PARAM-SELF 调用点扩展测试（合同过滤器参数位 + 嵌套语句回退）。

两条性质必须同时成立：
1. 有直接调用点时，chain 与试点口径完全一致（冻结 pin 不被改写）；
2. 一个直接调用点都没有时，合同声明为「函数值」的参数位（如
   `Duel.IsExistingMatchingCard(f,...)` 的第 0 位）算调用点。
"""
import unittest

from .. import closure_identity, closure_pool


class FilterPositionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        closure_pool.setup()

    def test_contract_declares_only_function_valued_positions(self):
        self.assertEqual(closure_identity.FILTER_POSITIONS.get(
            'IsExistingMatchingCard'), {0})
        self.assertEqual(closure_identity.FILTER_POSITIONS.get(
            'SelectMatchingCard'), {1})
        self.assertNotIn('IsAbleToGrave', closure_identity.FILTER_POSITIONS)

    def test_direct_sites_win_when_present(self):
        doc = {'functions': {'s.f': {'body': {'body': [
            {'node': 'LocalAssign', 'targets': [{'node': 'Name', 'id': 'x'}],
             'values': [{'node': 'Call', 'callee': {'node': 'Name',
                                                    'id': 's.f'}}]}]}}}}
        self.assertEqual(closure_identity._direct_sites(doc, 'f'),
                         ['/functions/s.f/body/body/0'])

    def test_filter_argument_is_a_widened_site(self):
        doc = {'functions': {'s.f': {'body': {'body': [
            {'node': 'CallStep', 'expr': {
                'node': 'Invoke', 'obj': {'node': 'Name', 'id': 'Duel'},
                'method': 'IsExistingMatchingCard',
                'args': [{'node': 'Field', 'obj': {'node': 'Name', 'id': 's'},
                          'name': 'f'}]}}]}}}}
        self.assertEqual(closure_identity._direct_sites(doc, 'f'), [])
        self.assertEqual(
            closure_identity._widened_sites(doc, 'f'),
            ['/functions/s.f/body/body/0/args/0'])

    def test_non_filter_position_is_not_a_site(self):
        doc = {'functions': {'s.f': {'body': {'body': [
            {'node': 'CallStep', 'expr': {
                'node': 'Invoke', 'obj': {'node': 'Name', 'id': 'Duel'},
                'method': 'SelectMatchingCard',
                'args': [{'node': 'Name', 'id': 'tp'},
                         {'node': 'Field', 'obj': {'node': 'Name', 'id': 's'},
                          'name': 'f'}]}}]}}}}
        self.assertEqual(
            closure_identity._widened_sites(doc, 'f'),
            ['/functions/s.f/body/body/0/args/1'])

    def test_unrelated_function_is_not_a_site(self):
        doc = {'functions': {'s.f': {'body': {'body': [
            {'node': 'CallStep', 'expr': {
                'node': 'Invoke', 'obj': {'node': 'Name', 'id': 'Duel'},
                'method': 'IsExistingMatchingCard',
                'args': [{'node': 'Field', 'obj': {'node': 'Name', 'id': 's'},
                          'name': 'other'}]}}]}}}}
        self.assertEqual(closure_identity._widened_sites(doc, 'f'), [])


if __name__ == '__main__':
    unittest.main()
