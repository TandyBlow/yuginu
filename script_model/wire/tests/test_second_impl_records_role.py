# -*- coding: utf-8 -*-
"""角色绑定记录内容对账测试：方法集合、实参别名、定义存在/参数/sha，与四类负控制。"""
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[2] / 'docs/wire'
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import records_content as rc  # noqa: E402
from slice_stage import records_role as rr  # noqa: E402
from slice_stage import records_role_neg as neg  # noqa: E402

SRC = '''local function cond(e)
\treturn e:GetHandler():IsFaceup()
end
function s.thcon(e,tp)
\treturn true
end
function s.thop(e,tp,...)
\treturn
end
function s.initial_effect(c)
\tlocal e1=Effect.CreateEffect(c)
\tlocal condition=cond
\te1:SetCondition(condition)
\te1:SetTarget(s.thcon)
\te1:SetOperation(s.thop)
\te1:SetValue(0x10)
\te1:SetCountLimit(1,0xff)
\te1:SetReset(RESET_PHASE+PHASE_END)
\tc:RegisterEffect(e1)
end
'''


def role(ptr, function, params=None, sha='x', obligation='O-CONDITION'):
    payload = {'definition': {'function': function,
                              'path': 'script/x.lua',
                              'script_sha256': sha}}
    if params is not None:
        payload['params'] = params
    return {'id': 'r', 'obligation': obligation,
            'evidence': {'source_ptr': ptr},
            'representations': [{'payload': payload}]}


def value_record(ptr, const_ref):
    return {'id': 'v', 'obligation': 'O-OPERATION',
            'evidence': {'source_ptr': ptr},
            'representations': [{'payload': {'const_ref': const_ref,
                                             'name': None}}]}


class RoleContentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = rc.script_index(SRC)
        cls.text = SRC
        cls.sha = __import__('hashlib').sha256(SRC.encode('utf-8')).hexdigest()

    def sources(self, path):
        return self.text if path == 'script/x.lua' else None

    def check(self, record):
        return rr.check_role('p', record, self.index, self.sources)

    def test_condition_via_local_alias(self):
        record = role('/functions/s.initial_effect/body/body/2/expr', 'cond',
                      ['e'], sha=self.sha)
        self.assertEqual(self.check(record)['status'], 'agrees')

    def test_condition_via_assignment_alias(self):
        record = role('/functions/s.initial_effect/body/body/2/expr', 'cond',
                      ['e'], sha=self.sha)
        row = self.check(record)
        self.assertEqual(row['status'], 'agrees')

    def test_target_and_operation_roles(self):
        record = role('/functions/s.initial_effect/body/body/3/expr',
                      's.thcon', ['e', 'tp'], sha=self.sha,
                      obligation='O-TARGET')
        self.assertEqual(self.check(record)['status'], 'agrees')
        record = role('/functions/s.initial_effect/body/body/4/expr',
                      's.thop', ['e', 'tp', '...'], sha=self.sha,
                      obligation='O-OPERATION')
        row = self.check(record)
        self.assertEqual(row['status'], 'agrees')
        self.assertEqual(row['definition']['vararg'], True)
        # 记录漏掉 `...` 时如实报 vararg_marker_missing，不当作通过
        omitted = role('/functions/s.initial_effect/body/body/4/expr',
                       's.thop', ['e', 'tp'], sha=self.sha,
                       obligation='O-OPERATION')
        self.assertEqual(self.check(omitted)['status'],
                         'vararg_marker_missing')

    def test_value_claim_form(self):
        record = value_record('/functions/s.initial_effect/body/body/5/expr',
                              '0x10')
        self.assertEqual(self.check(record)['status'], 'agrees')

    def test_count_and_reset_forms(self):
        record = {'id': 'l', 'obligation': 'O-LIMIT',
                  'evidence': {'source_ptr':
                               '/functions/s.initial_effect/body/body/6/expr'},
                  'representations': [{'payload': {'count': 1}}]}
        self.assertEqual(self.check(record)['status'], 'agrees')
        record = {'id': 'd', 'obligation': 'O-DURATION',
                  'evidence': {'source_ptr':
                               '/functions/s.initial_effect/body/body/7/expr'},
                  'representations': [{'payload': {
                      'mask_members': ['RESET_PHASE', 'PHASE_END']}}]}
        self.assertEqual(self.check(record)['status'], 'agrees')

    def test_wrong_function_and_missing_method(self):
        record = role('/functions/s.initial_effect/body/body/3/expr',
                      's.thop', ['e', 'tp'], sha=self.sha,
                      obligation='O-TARGET')
        self.assertEqual(self.check(record)['status'], 'role_argument_differs')
        record = role('/functions/s.initial_effect/body/body/8/expr',
                      's.thcon', ['e', 'tp'], sha=self.sha)
        self.assertEqual(self.check(record)['status'], 'role_call_missing')

    def test_definition_problems(self):
        record = role('/functions/s.initial_effect/body/body/3/expr',
                      's.thcon', ['invented', 'tp'], sha=self.sha,
                      obligation='O-TARGET')
        self.assertEqual(self.check(record)['status'], 'params_differ')
        record = role('/functions/s.initial_effect/body/body/3/expr',
                      's.thcon', ['e', 'tp'], sha='0' * 64,
                      obligation='O-TARGET')
        self.assertEqual(self.check(record)['status'],
                         'script_sha256_differs')


class RoleNegativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = rc.script_index(SRC)
        cls.text = SRC
        cls.sha = __import__('hashlib').sha256(SRC.encode('utf-8')).hexdigest()
        cls.cache = {}
        cls.records = [
            role('/functions/s.initial_effect/body/body/3/expr', 's.thcon',
                 ['e', 'tp'], sha=cls.sha, obligation='O-TARGET'),
            value_record('/functions/s.initial_effect/body/body/5/expr',
                         '0x10')]

    def sources(self, path):
        return self.text if path == 'script/x.lua' else None

    def test_invent_function_control(self):
        case = neg.negative_invent_role_function(
            self.records[0], self.index, self.sources, self.cache,
            rr.check_role)
        self.assertTrue(case['detected'])
        self.assertEqual(case['observed'], 'role_argument_differs')

    def test_wrong_params_control(self):
        case = neg.negative_wrong_params(self.records[0], self.index,
                                         self.sources, self.cache,
                                         rr.check_role)
        self.assertTrue(case['detected'])
        self.assertEqual(case['observed'], 'params_differ')

    def test_wrong_sha_control(self):
        case = neg.negative_wrong_script_sha(self.records[0], self.index,
                                             self.sources, self.cache,
                                             rr.check_role)
        self.assertTrue(case['detected'])
        self.assertEqual(case['observed'], 'script_sha256_differs')

    def test_wrong_value_control(self):
        case = neg.negative_wrong_value(self.records[1], self.index,
                                        self.sources, self.cache,
                                        rr.check_role)
        self.assertTrue(case['detected'])
        self.assertEqual(case['observed'], 'role_argument_differs')

    def test_no_fixture_is_reported(self):
        cases = neg.run_negatives('p', [], self.index, self.sources,
                                  self.cache, rr.check_role)
        self.assertEqual(cases['wrong_params@p']['status'], 'no_fixture')
        self.assertFalse(cases['wrong_params@p']['detected'])


if __name__ == '__main__':
    unittest.main()
