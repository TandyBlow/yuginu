# -*- coding: utf-8 -*-
"""依赖记录（O-DEP）内容对账测试：终点映射、嵌套定位、实参比较与三条负控制。"""
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[2] / 'docs/wire'
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import records_content as rc  # noqa: E402
from slice_stage import records_dep_neg as neg  # noqa: E402

SRC = '''function s.target(e,tp,eg,ep,ev,re,r,rp,chk)
\tif chk==0 then return Duel.IsExistingMatchingCard(s.filter,tp,LOCATION_DECK,0,1,nil) end
\tlocal g=Duel.GetMatchingGroup(s.filter,tp,LOCATION_DECK,0,nil)
\tDuel.SetOperationInfo(0,CATEGORY_TOHAND,g,1,0,0)
\tlocal c=e:GetHandler()
\tlocal f=function(tc)
\t\treturn tc:IsType(TYPE_MONSTER) and Duel.SendtoGrave(tc,REASON_EFFECT)~=0
\tend
\treturn f(g)
end
'''


def dep(ptr, primitive='PC-DUEL-SENDTOGRAVE', args=None):
    return {'id': 'd', 'obligation': 'O-DEP',
            'evidence': {'source_ptr': ptr},
            'representations': [{'payload': {
                'target': {'primitive_id': primitive, 'domain_id': None,
                           'ref_kind': 'primitive'},
                'args': args or []}}]}


class DepContentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = rc.script_index(SRC)
        cls.names = rc.primitive_names()

    def check(self, record):
        return rc.check_record('p', record, self.index, self.names)

    def test_endpoint_in_nested_function_is_found(self):
        # 源码该调用有实参、记录一字未写 → 覆盖缺口（args_undeclared），不是一致
        record = dep('/functions/s.target/body/body/4/values/0/body/body/0')
        self.assertEqual(self.check(record)['status'], 'args_undeclared')

    def test_std_primitive_maps_to_bare_name(self):
        record = dep('/functions/s.target/body/body/2',
                     primitive='PC-DUEL-SETOPINFO')
        self.assertEqual(self.check(record)['status'], 'args_undeclared')

    def test_wrong_endpoint_is_reported(self):
        record = dep('/functions/s.target/body/body/2',
                     primitive='PC-CREATEEFFECT')
        self.assertEqual(self.check(record)['status'], 'endpoint_differs')

    def test_arg_literal_is_compared(self):
        wrong = dep('/functions/s.target/body/body/2',
                    primitive='PC-DUEL-SETOPINFO',
                    args=[{'slot': 1, 'literal': 'REASON_EFFECT',
                           'value_kind': 'const_ref'}])
        self.assertEqual(self.check(wrong)['status'], 'args_differ')
        right = dep('/functions/s.target/body/body/4/values/0/body/body/0',
                    primitive='PC-DUEL-SENDTOGRAVE',
                    args=[{'slot': 1, 'literal': 'REASON_EFFECT',
                           'value_kind': 'const_ref'}])
        row = self.check(right)
        self.assertEqual(row['status'], 'agrees')
        self.assertEqual(row['args_compared'], 1)

    def test_broken_pointer_is_reported(self):
        record = dep('/functions/s.target/body/body/4/values/0/body/body/0/999')
        self.assertEqual(self.check(record)['status'], 'path_not_comparable')


class DepNegativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = rc.script_index(SRC)
        cls.names = rc.primitive_names()
        cls.records = [
            dep('/functions/s.target/body/body/4/values/0/body/body/0',
                primitive='PC-DUEL-SENDTOGRAVE',
                args=[{'slot': 1, 'literal': 'REASON_EFFECT',
                       'value_kind': 'const_ref'}])]

    def test_invent_endpoint_control(self):
        case = neg.negative_invent_endpoint(self.records[0], self.index,
                                            self.names, rc.check_record)
        self.assertTrue(case['detected'])
        self.assertEqual(case['observed'], 'endpoint_differs')

    def test_wrong_arg_control(self):
        case = neg.negative_wrong_arg(self.records[0], self.index, self.names,
                                      rc.check_record)
        self.assertTrue(case['detected'])
        self.assertEqual(case['observed'], 'args_differ')

    def test_corrupt_pointer_control(self):
        case = neg.negative_corrupt_ptr(self.records[0], self.index,
                                        self.names, rc.check_record)
        self.assertTrue(case['detected'])
        self.assertEqual(case['observed'], 'path_not_comparable')

    def test_no_fixture_is_reported(self):
        cases = neg.run_negatives('p', [], self.index, self.names,
                                  rc.check_record)
        self.assertEqual(cases['invent_endpoint@p']['status'], 'no_fixture')
        self.assertFalse(cases['invent_endpoint@p']['detected'])


if __name__ == '__main__':
    unittest.main()
