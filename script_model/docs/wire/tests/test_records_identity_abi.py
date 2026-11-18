# -*- coding: utf-8 -*-
"""A-3：合同 ABI 形参种类（IR-PARAM-SELF / IR-PARAM-HANDLER）。"""
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import full_pool_content as fpc  # noqa: E402
from slice_stage import records_attr  # noqa: E402

SELF = ('function s.f(c)\n'
        ' c:GetCode()\n'
        'end\n')
HANDLER = ('function s.f(e,tp,eg,ep,ev,re,r,rp,chk)\n'
           ' e:GetHandler()\n'
           'end\n')
SELF_PTR = '/functions/s.f/body/body/0/expr'
HANDLER_PTR = '/functions/s.f/body/body/0/expr'


def record(ptr, rule, kind):
    return {'obligation': 'O-IDENT',
            'evidence': {'source_ptr': ptr},
            'representations': [{'kind': 'identity_proof', 'payload': {
                'rule_id': rule, 'chain': ['/functions/s.f', ptr],
                'recv_kind': kind}}]}


def check(source, ptr, rule, kind):
    view = fpc.load_view(source)
    return records_attr.check_ident('script/x.lua', record(ptr, rule, kind),
                                    view['statements'], view['top'],
                                    view['functions'])


class IdentityAbiTests(unittest.TestCase):

    def test_self_first_param_is_card(self):
        row = check(SELF, SELF_PTR, 'IR-PARAM-SELF', 'Card')
        self.assertEqual(row['status'], 'agrees')
        self.assertEqual(row['expected_kind'], 'Card')

    def test_self_wrong_kind_is_rejected(self):
        row = check(SELF, SELF_PTR, 'IR-PARAM-SELF', 'Effect')
        self.assertEqual(row['status'], 'recv_kind_differs')

    def test_handler_effect_param(self):
        row = check(HANDLER, HANDLER_PTR, 'IR-PARAM-HANDLER', 'Effect')
        self.assertEqual(row['status'], 'agrees')
        self.assertEqual(row['expected_kind'], 'Effect')

    def test_handler_ep_is_player(self):
        source = ('function s.f(e,tp,eg,ep,ev,re,r,rp,chk)\n'
                  ' ep:GetCode()\n'
                  'end\n')
        row = check(source, HANDLER_PTR, 'IR-PARAM-HANDLER', 'Player')
        self.assertEqual(row['status'], 'agrees')
        self.assertEqual(row['expected_kind'], 'Player')

    def test_handler_wrong_kind_is_rejected(self):
        row = check(HANDLER, HANDLER_PTR, 'IR-PARAM-HANDLER', 'Card')
        self.assertEqual(row['status'], 'recv_kind_differs')

    def test_unknown_param_stays_ungrounded(self):
        source = ('function s.f(x)\n'
                  ' x:GetCode()\n'
                  'end\n')
        row = check(source, HANDLER_PTR, 'IR-PARAM-HANDLER', 'Card')
        self.assertEqual(row['status'], 'receiver_grounded_only')


if __name__ == '__main__':
    unittest.main()
