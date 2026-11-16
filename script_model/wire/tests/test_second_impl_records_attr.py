# -*- coding: utf-8 -*-
"""装配动作（O-DECL-ATTR）与身份链（O-IDENT）记录的内容对账测试。"""
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[2] / 'docs/wire'
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import records_attr as ra  # noqa: E402

SRC = '''function s.initial_effect(c)
\tlocal e1=Effect.CreateEffect(c)
\te1:SetType(EFFECT_TYPE_ACTIVATE)
\te1:SetCountLimit(0xff)
\tc:RegisterEffect(e1)
end
function s.spop(e,tp,eg,ep,ev,re,r,rp)
\tif Duel.SSet(tp,c)~=0 then
\t\tlocal e2=Effect.CreateEffect(e:GetHandler())
\t\te2:SetType(EFFECT_TYPE_SINGLE)
\t\te2:SetCode(EFFECT_CANNOT_TRIGGER)
\tend
end
'''


def decl(ptr, **arg):
    return {'id': 'd', 'obligation': 'O-DECL-ATTR',
            'evidence': {'source_ptr': ptr},
            'representations': [{'payload': {
                'arg': dict(arg), 'role': 'role', 'effect_binding': None}}]}


def ident(ptr, chain, rule='IR-LOCAL-CREATE', recv='Effect'):
    return {'id': 'i', 'obligation': 'O-IDENT',
            'evidence': {'source_ptr': ptr},
            'representations': [{'payload': {
                'chain': chain, 'recv_kind': recv, 'rule_id': rule}}]}


class AttrTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stmts = ra._statements(SRC)
        cls.tops = ra.records_repr.mine_top_statements(SRC)
        cls.fns = ra._functions(SRC)

    def test_literal_is_compared_by_value(self):
        ptr = '/functions/s.initial_effect/body/body/2/expr'
        record = decl(ptr, literal=255, value_kind='lit')
        self.assertEqual(ra.check_decl_attr('p', record, self.stmts)['status'],
                         'agrees')
        wrong = decl(ptr, literal=256, value_kind='lit')
        self.assertEqual(ra.check_decl_attr('p', wrong, self.stmts)['status'],
                         'args_differ')

    def test_const_ref_is_compared(self):
        ptr = '/functions/s.initial_effect/body/body/1/expr'
        ok = decl(ptr, const_ref='EFFECT_TYPE_ACTIVATE',
                  value_kind='const_ref')
        self.assertEqual(ra.check_decl_attr('p', ok, self.stmts)['status'],
                         'agrees')
        bad = decl(ptr, const_ref='EFFECT_TYPE_SINGLE', value_kind='const_ref')
        self.assertEqual(ra.check_decl_attr('p', bad, self.stmts)['status'],
                         'args_differ')

    def test_non_call_statement_is_reported(self):
        ptr = '/functions/s.initial_effect/body/body/0'
        record = decl(ptr, const_ref='X', value_kind='const_ref')
        self.assertEqual(ra.check_decl_attr('p', record, self.stmts)['status'],
                         'not_an_assembly_call')


class IdentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stmts = ra._statements(SRC)
        cls.tops = ra.records_repr.mine_top_statements(SRC)
        cls.fns = ra._functions(SRC)

    def check(self, record):
        return ra.check_ident('p', record, self.stmts, self.tops, self.fns)

    def test_local_create_chain_agrees(self):
        record = ident(
            '/functions/s.spop/body/body/0/branches/0/body/body/1/expr',
            ['/functions/s.spop/body/body/0/branches/0/body/body/0/values/0',
             '/functions/s.spop/body/body/0/branches/0/body/body/1/expr'])
        self.assertEqual(self.check(record)['status'], 'agrees')

    def test_local_create_detects_other_receiver(self):
        record = ident(
            '/functions/s.spop/body/body/0/branches/0/body/body/1/expr',
            ['/functions/s.spop/body/body/0/branches/0/body/body/0/values/0',
             '/functions/s.initial_effect/body/body/1/expr'])
        self.assertEqual(self.check(record)['status'], 'receiver_differs')

    def test_param_handler_uses_declared_name(self):
        # 使用点的接收者 `e` 是 s.spop 自己声明的第一个参数
        record = ident(
            '/functions/s.spop/body/body/0/branches/0/body/body/0/values/0',
            ['/functions/s.spop',
             '/functions/s.spop/body/body/0/branches/0/body/body/0/values/0'],
            rule='IR-PARAM-HANDLER')
        case = self.check(record)
        # 参数只能证明「名字有依据」，不能证明运行时种类 → 如实未判，不是 agrees
        self.assertEqual(case['status'], 'receiver_grounded_only')
        self.assertEqual(case['grounding'], 'parameter')
        self.assertEqual(case['reason'], 'parameter_kind_not_in_source')

    def test_unbound_receiver_is_reported(self):
        # s.spop 里没有声明 `c`，把别的函数的语句挂到它名下 → 接收者无依据
        record = ident('/functions/s.initial_effect/body/body/3/expr',
                       ['/functions/s.spop',
                        '/functions/s.initial_effect/body/body/3/expr'],
                       rule='IR-PARAM-SELF', recv='Card')
        self.assertEqual(self.check(record)['status'], 'receiver_unbound')

    def test_alias_rule_is_left_unchecked(self):
        record = ident(
            '/functions/s.spop/body/body/0/branches/0/body/body/1/expr',
            ['/functions/s.spop',
             '/functions/s.spop/body/body/0/branches/0/body/body/0/values/0'],
            rule='IR-ALIAS')
        self.assertEqual(self.check(record)['status'],
                         'chain_located_rule_unchecked')

    def test_broken_link_is_reported(self):
        record = ident(
            '/functions/s.spop/body/body/0/branches/0/body/body/1/expr',
            ['/functions/s.spop/body/body/0/branches/0/body/body/0/values/0',
             '/functions/s.spop/body/body/9'])
        self.assertEqual(self.check(record)['status'],
                         'chain_statement_missing')


class NegativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stmts = ra._statements(SRC)
        cls.tops = ra.records_repr.mine_top_statements(SRC)
        cls.fns = ra._functions(SRC)

    def test_wrong_literal_control(self):
        record = decl('/functions/s.initial_effect/body/body/2/expr',
                      literal=255, value_kind='lit')
        case = ra.negative_wrong_literal(record, self.stmts, self.tops,
                                         self.fns)
        self.assertTrue(case['detected'])
        self.assertEqual(case['observed'], 'args_differ')

    def test_corrupt_chain_control(self):
        record = ident(
            '/functions/s.spop/body/body/0/branches/0/body/body/1/expr',
            ['/functions/s.spop/body/body/0/branches/0/body/body/0/values/0',
             '/functions/s.spop/body/body/0/branches/0/body/body/1/expr'])
        case = ra.negative_corrupt_chain(record, self.stmts, self.tops,
                                         self.fns)
        self.assertTrue(case['detected'])

    def test_no_fixture_is_reported_not_hidden(self):
        cases = ra.run_negatives(
            'p', [ident('/functions/s.spop/body/body/0/branches/0/cond',
                        ['/functions/s.spop'],
                        rule='IR-ALIAS')],
            self.stmts, self.tops, self.fns)
        self.assertEqual(cases['wrong_literal@p']['status'], 'no_fixture')
        self.assertFalse(cases['wrong_literal@p']['detected'])


if __name__ == '__main__':
    unittest.main()
