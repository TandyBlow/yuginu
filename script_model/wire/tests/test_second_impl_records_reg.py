# -*- coding: utf-8 -*-
"""注册/触发码/动作记录内容对账测试。"""
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[2] / 'docs/wire'
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import records_content as rc  # noqa: E402
from slice_stage import records_reg as rg  # noqa: E402
from slice_stage import records_reg_neg as neg  # noqa: E402

SRC = '''function s.initial_effect(c)
\tlocal e1=Effect.CreateEffect(c)
\te1:SetType(EFFECT_TYPE_SINGLE)
\te1:SetCode(EFFECT_CANNOT_ATTACK)
\tc:RegisterEffect(e1)
\tlocal e2=Effect.CreateEffect(c)
\te2:SetType(EFFECT_TYPE_SINGLE)
\te2:SetCode(EFFECT_CHANGE_CODE)
\tDuel.PayLPCost(tp,500)
end
'''

BUILD = '/functions/s.initial_effect/body/body/0/values/0'
CREATION = '/functions/s.initial_effect/body/body/0/values/0'


def decl(ptr, binding):
    return {'id': 'script/x.lua#' + ptr + '#O-DECL-ATTR',
            'obligation': 'O-DECL-ATTR',
            'evidence': {'source_ptr': ptr},
            'representations': [{'payload': {'effect_binding': binding,
                                             'arg': {}, 'role': 'r'}}]}


class RegistrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = rc.script_index(SRC)
        cls.d1 = decl('/functions/s.initial_effect/body/body/1/expr', BUILD)
        cls.d2 = decl('/functions/s.initial_effect/body/body/2/expr', BUILD)
        cls.by_id = {cls.d1['id']: cls.d1, cls.d2['id']: cls.d2}

    def record(self, assembly, creation=CREATION):
        return {'id': 'reg', 'obligation': 'O-REG',
                'evidence': {'source_ptr': '/effects/0'},
                'representations': [{'payload': {
                    'assembly': assembly,
                    'creation': {'call_ptr': creation}}}]}

    def test_assembly_agrees(self):
        record = self.record([self.d1['id'], self.d2['id']])
        self.assertEqual(rg.check_registration('p', record, self.index,
                                               self.by_id)['status'],
                         'agrees')

    def test_missing_assembly_record(self):
        record = self.record([self.d1['id'], 'script/x.lua#nope#O-DECL-ATTR'])
        self.assertEqual(rg.check_registration('p', record, self.index,
                                               self.by_id)['status'],
                         'assembly_record_missing')

    def test_cross_effect_binding(self):
        other = decl('/functions/s.initial_effect/body/body/6/expr',
                     '/functions/s.initial_effect/body/body/5/values/0')
        by_id = dict(self.by_id)
        by_id[other['id']] = other
        record = self.record([self.d1['id'], other['id']])
        self.assertEqual(rg.check_registration('p', record, self.index,
                                               by_id)['status'],
                         'assembly_cross_effect')

    def test_creation_must_be_effect_creation(self):
        record = self.record([self.d1['id']],
                             creation='/functions/s.initial_effect/body/body/3/expr')
        self.assertEqual(rg.check_registration('p', record, self.index,
                                               self.by_id)['status'],
                         'creation_not_effect_creation')


class TriggerActionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = rc.script_index(SRC)
        cls.names = rc.primitive_names()

    def test_trigger_code_and_type_agree(self):
        # `SetType` 在上一句，跨语句收集后应判一致（见 records_trigger）
        record = {'id': 't', 'obligation': 'O-TRIGGER',
                  'evidence': {'source_ptr':
                               '/functions/s.initial_effect/body/body/2/expr'},
                  'representations': [{'payload': {
                      'code': 'EFFECT_CANNOT_ATTACK',
                      'effect_type': 'EFFECT_TYPE_SINGLE'}}]}
        row = rg.check_trigger('p', record, self.index)
        self.assertEqual(row['status'], 'agrees')
        self.assertEqual(row['source_code'], 'EFFECT_CANNOT_ATTACK')
        self.assertEqual(row['claimed_effect_type'], 'EFFECT_TYPE_SINGLE')

    def test_trigger_code_differs(self):
        record = {'id': 't', 'obligation': 'O-TRIGGER',
                  'evidence': {'source_ptr':
                               '/functions/s.initial_effect/body/body/2/expr'},
                  'representations': [{'payload': {
                      'code': 'EFFECT_INVENTED'}}]}
        self.assertEqual(rg.check_trigger('p', record, self.index)['status'],
                         'code_differs')

    def test_action_args_are_compared(self):
        record = {'id': 'a', 'obligation': 'O-ACTION',
                  'evidence': {'source_ptr':
                               '/functions/s.initial_effect/body/body/7/expr'},
                  'representations': [{'payload': {
                      'primitive_id': 'PC-DUEL-PAYLPCOST',
                      'args': [{'slot': 0, 'literal': 'tp',
                                'value_kind': 'name'},
                               {'slot': 1, 'literal': 500,
                                'value_kind': 'lit'}]}}]}
        row = rg.check_action('p', record, self.index, self.names)
        self.assertEqual(row['status'], 'agrees')
        self.assertEqual(row['args_compared'], 2)
        wrong = {'id': 'a', 'obligation': 'O-ACTION',
                 'evidence': {'source_ptr':
                              '/functions/s.initial_effect/body/body/7/expr'},
                 'representations': [{'payload': {
                     'primitive_id': 'PC-DUEL-PAYLPCOST',
                     'args': [{'slot': 1, 'literal': 600,
                               'value_kind': 'lit'}]}}]}
        self.assertEqual(rg.check_action('p', wrong, self.index,
                                         self.names)['status'],
                         'args_differ')


class RegNegativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = rc.script_index(SRC)
        cls.d1 = decl('/functions/s.initial_effect/body/body/1/expr', BUILD)
        cls.by_id = {cls.d1['id']: cls.d1}
        cls.names = rc.primitive_names()

    def test_inject_assembly_control(self):
        from slice_stage import records_reg as reg
        record = {'id': 'reg', 'obligation': 'O-REG',
                  'evidence': {'source_ptr': '/effects/0'},
                  'representations': [{'payload': {
                      'assembly': [self.d1['id']],
                      'creation': {'call_ptr': CREATION}}}]}
        case = neg.negative_inject_assembly(
            record, self.index, self.by_id,
            lambda p, r, i, b: reg.check_registration(p, r, i, b))
        self.assertTrue(case['detected'])
        self.assertEqual(case['observed'], 'assembly_record_missing')

    def test_swap_code_control(self):
        from slice_stage import records_reg as reg
        record = {'id': 't', 'obligation': 'O-TRIGGER',
                  'evidence': {'source_ptr':
                               '/functions/s.initial_effect/body/body/2/expr'},
                  'representations': [{'payload': {
                      'code': 'EFFECT_CANNOT_ATTACK'}}]}
        case = neg.negative_swap_code(
            record, self.index, lambda p, r, i: reg.check_trigger(p, r, i))
        self.assertTrue(case['detected'])
        self.assertEqual(case['observed'], 'code_differs')

    def test_wrong_action_arg_control(self):
        from slice_stage import records_reg as reg
        record = {'id': 'a', 'obligation': 'O-ACTION',
                  'evidence': {'source_ptr':
                               '/functions/s.initial_effect/body/body/7/expr'},
                  'representations': [{'payload': {
                      'primitive_id': 'PC-DUEL-PAYLPCOST',
                      'args': [{'slot': 1, 'literal': 500,
                                'value_kind': 'lit'}]}}]}
        case = neg.negative_wrong_action_arg(
            record, self.index, self.names,
            lambda p, r, i, n: reg.check_action(p, r, i, n))
        self.assertTrue(case['detected'])
        self.assertEqual(case['observed'], 'args_differ')


if __name__ == '__main__':
    unittest.main()
