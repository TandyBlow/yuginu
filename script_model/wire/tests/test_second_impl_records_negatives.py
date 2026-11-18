# -*- coding: utf-8 -*-
"""方向审计四类负控制 + 遗漏/凭空记录的回归测试。"""
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[2] / 'docs/wire'
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import full_pool_content as fpc  # noqa: E402
from slice_stage import records_content as rc  # noqa: E402
from slice_stage import records_negatives as neg  # noqa: E402

SRC = '''function s.f(c,e,tp)
\tlocal d=Duel.GetMatchingGroup(nil,tp,LOCATION_DECK,0,nil)
\tif c then
\t\treturn d:GetCount()
\tend
\tDuel.SendtoGrave(d,REASON_EFFECT,7)
end
'''


def ident(ptr, rule='IR-PARAM-SELF', recv='Card'):
    return {'id': 'i', 'obligation': 'O-IDENT',
            'evidence': {'source_ptr': ptr},
            'representations': [{'payload': {'rule_id': rule, 'recv_kind': recv,
                                             'chain': [ptr]}}]}


def dep(ptr, primitive='PC-DUEL-SENDTOGRAVE', args=None):
    return {'id': 'd', 'obligation': 'O-DEP',
            'evidence': {'source_ptr': ptr},
            'representations': [{'payload': {
                'target': {'primitive_id': primitive, 'domain_id': None,
                           'ref_kind': 'primitive'},
                'args': args or []}}]}


class NegativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        view = fpc.load_view(SRC)
        cls.view = view
        cls.names = rc.primitive_names()

    def test_wrong_receiver_kind_not_agreed(self):
        record = ident('/functions/s.f/body/body/1/branches/0/cond')
        case = neg.wrong_receiver_kind('p', record, self.view, self.names, {})
        self.assertTrue(case['detected'])
        self.assertNotEqual(case['observed'], 'agrees')
        self.assertIn(case['observed'], ('recv_kind_differs',
                                        'receiver_grounded_only'))

    def test_wrong_numeric_argument_detected(self):
        record = dep('/functions/s.f/body/body/2',
                     args=[{'slot': 2, 'literal': 7, 'value_kind': 'lit'}])
        base = fpc.check_script('p', [record], self.view, self.names,
                                lambda _p: None, {}, {})[0]
        self.assertEqual(base['status'], 'agrees')
        case = neg.wrong_numeric_argument('p', record, self.view, self.names, {})
        self.assertTrue(case['detected'])
        self.assertEqual(case['observed'], 'args_differ')

    def test_same_method_other_receiver_detected(self):
        # 源码是 Duel.SendtoGrave；把期望终点改成 Card.SendtoGrave（同名不同接收者）
        names = dict(self.names)
        names['PC-FAKE-CARD-SENDTOGRAVE'] = 'Card.SendtoGrave'
        record = dep('/functions/s.f/body/body/2',
                     primitive='PC-FAKE-CARD-SENDTOGRAVE')
        row = rc.check_record('p', record, self.view['index'], names)
        self.assertEqual(row['status'], 'endpoint_receiver_differs')

    def test_shadowed_receiver_detected(self):
        source = SRC.replace('\tlocal d=', '\tlocal Duel=d or nil\n\tlocal d=')
        view = fpc.load_view(source)
        row = rc.check_record('p', dep('/functions/s.f/body/body/3'),
                              view['index'], self.names)
        self.assertEqual(row['status'], 'endpoint_receiver_shadowed')

    def test_expression_argument_pointer_is_checked(self):
        record = dep('/functions/s.f/body/body/2', args=[
            {'slot': 0, 'literal': None, 'value_kind': 'expr',
             'ptr': '/functions/s.f/body/body/2/expr/args/0'}])
        row = fpc.check_script('p', [record], self.view, self.names,
                               lambda _p: None, {}, {})[0]
        self.assertEqual(row['status'], 'agrees')
        case = neg.wrong_expr_slot('p', record, self.view, self.names, {})
        self.assertTrue(case['detected'])
        self.assertEqual(case['observed'], 'args_differ')

    def test_unresolved_argument_pointer_is_reported(self):
        record = dep('/functions/s.f/body/body/2', args=[
            {'slot': 0, 'literal': None, 'value_kind': 'expr',
             'ptr': '/functions/s.f/body/body/2/expr/args/9'}])
        row = fpc.check_script('p', [record], self.view, self.names,
                               lambda _p: None, {}, {})[0]
        self.assertNotEqual(row['status'], 'agrees')
        self.assertEqual(row['args_mismatched'][0]['reason'],
                         'arg_ptr_unresolved')

    def test_zero_argument_call_is_fully_verified(self):
        record = dep('/functions/s.f/body/body/2')
        row = fpc.check_script('p', [record], self.view, self.names,
                               lambda _p: None, {}, {})[0]
        # 源码 `Duel.SendtoGrave(d,REASON_EFFECT,7)` 有 3 个实参而记录没写 → 覆盖缺口
        self.assertEqual(row['status'], 'args_undeclared')
        self.assertEqual(row['source_arg_count'], 3)

    def test_nil_argument_is_compared(self):
        record = dep('/functions/s.f/body/body/2', args=[
            {'slot': 2, 'literal': None, 'value_kind': 'lit'}])
        row = fpc.check_script('p', [record], self.view, self.names,
                               lambda _p: None, {}, {})[0]
        self.assertEqual(row['status'], 'args_differ')
        self.assertEqual(row['args_mismatched'][0]['reason'],
                         'claimed_nil_differs')

    def test_dropped_arguments_are_detected(self):
        record = dep('/functions/s.f/body/body/2', args=[
            {'slot': 2, 'literal': 7, 'value_kind': 'lit'}])
        case = neg.dropped_arguments('p', record, self.view, self.names, {})
        self.assertTrue(case['detected'])
        self.assertEqual(case['observed'], 'args_undeclared')

    def test_removed_record_detected(self):
        # 语句 1 是依赖位点（`d:GetCount()` 的接收者是脚本内局部）
        records = [ident('/functions/s.f/body/body/1/branches/0/cond',
                         'IR-ALIAS', 'Param'),
                   {'id': 'd', 'obligation': 'O-DEP',
                    'evidence': {'source_ptr': '/functions/s.f/body/body/1'},
                    'representations': [{'payload': {
                        'target': {'primitive_id': 'PC-GROUP-GETCOUNT',
                                   'domain_id': None,
                                   'ref_kind': 'primitive'}, 'args': []}}]}]
        case = neg.removed_record('p', records, self.view, self.names)
        self.assertTrue(case['detected'])
        self.assertEqual(case['expected'], 'unrecorded_sites_increase')

    def test_invented_record_detected(self):
        case = neg.invented_record('p', [], self.view, self.names)
        self.assertTrue(case['detected'])

    def test_plain_text_boolean_and_quoted_string_compare(self):
        self.assertTrue(__import__(
            'slice_stage.records_attr', fromlist=['x'])._same_literal(
            'true', True))
        self.assertTrue(__import__(
            'slice_stage.records_attr', fromlist=['x'])._same_literal(
            '"Greater"', 'Greater'))
        self.assertFalse(__import__(
            'slice_stage.records_attr', fromlist=['x'])._same_literal(
            '7', 999))


if __name__ == '__main__':
    unittest.main()
