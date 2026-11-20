# -*- coding: utf-8 -*-
"""domain_call_slot 独立对账：终点/接收者/实参，正例与负例。"""
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import full_pool_content as fpc  # noqa: E402
from slice_stage import records_domain  # noqa: E402
from verify_closure_contract_nested import check_payload  # noqa: E402

SRC = ('function s.f(c)\n'
       ' return c:IsFaceup()\n'
       'end\n'
       'function s.g()\n'
       ' return Duel.GetMatchingGroup(nil,0,1,0,nil)\n'
       'end\n'
       'function s.h(c,p,race)\n'
       ' return c[p][race]:Clear()\n'
       'end\n'
       'function s.d(c)\n'
       ' return aux.X()(c)\n'
       'end\n'
       'function s.i(val,i,c)\n'
       ' return val[i](c)\n'
       'end\n')
PTR = '/functions/s.f/body/body/0/values/0'
GPTR = '/functions/s.g/body/body/0/values/0'


def record(ptr, endpoint, receiver=None, args=None):
    payload = {'endpoint': endpoint, 'call_ptr': ptr,
               'receiver': receiver or {'kind': 'name', 'ptr': ptr + '/obj'},
               'args': args or [], 'order': 0}
    return {'id': 'x', 'obligation': 'O-DEP',
            'evidence': {'source_ptr': ptr},
            'representations': [{'kind': 'domain_call_slot',
                                 'payload': payload}]}


class DomainRecordTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.index = fpc.load_view(SRC)['index']

    def test_invoke_agrees(self):
        self.assertEqual(
            records_domain.check_record('p', record(PTR, 'IsFaceup'),
                                        self.index)['status'],
            'agrees')

    def test_wrong_endpoint_differs(self):
        self.assertEqual(
            records_domain.check_record('p', record(PTR, 'IsType'),
                                        self.index)['status'],
            'endpoint_differs')

    def test_call_args_agree(self):
        args = [{'slot': i, 'value_kind': 'lit', 'literal': value,
                 'ptr': None}
                for i, value in enumerate([None, 0, 1, 0, None])]
        payload = record(GPTR, 'Duel.GetMatchingGroup',
                         {'kind': 'name', 'ptr': GPTR + '/callee/obj'}, args)
        self.assertEqual(
            records_domain.check_record('p', payload, self.index)['status'],
            'agrees')

    def test_wrong_arg_value_differs(self):
        args = [{'slot': 1, 'value_kind': 'lit', 'literal': 9, 'ptr': None}]
        payload = record(GPTR, 'Duel.GetMatchingGroup',
                         {'kind': 'name', 'ptr': GPTR + '/callee/obj'}, args)
        self.assertEqual(
            records_domain.check_record('p', payload, self.index)['status'],
            'args_differ')

    def test_dynindex_receiver_agrees(self):
        ptr = '/functions/s.h/body/body/0/values/0'
        payload = record(ptr, 'Clear',
                         {'kind': 'Index', 'ptr': ptr + '/obj'})
        self.assertEqual(
            records_domain.check_record('p', payload, self.index)['status'],
            'agrees')

    def test_dynamic_call_agrees(self):
        ptr = '/functions/s.d/body/body/0/values/0'
        args = [{'slot': 0, 'value_kind': 'name', 'literal': 'c',
                 'ptr': None}]
        payload = record(ptr, '<dynamic>',
                         {'kind': 'call', 'ptr': ptr + '/callee'}, args)
        self.assertEqual(
            records_domain.check_record('p', payload, self.index)['status'],
            'agrees')

    def test_indexed_call_agrees(self):
        ptr = '/functions/s.i/body/body/0/values/0'
        args = [{'slot': 0, 'value_kind': 'name', 'literal': 'c',
                 'ptr': None}]
        payload = record(ptr, '<indexed>',
                         {'kind': 'index', 'ptr': ptr + '/callee'}, args)
        self.assertEqual(
            records_domain.check_record('p', payload, self.index)['status'],
            'agrees')

    def test_contract_shape(self):
        payload = record(PTR, 'IsFaceup')['representations'][0]['payload']
        self.assertIsNone(check_payload('domain_call_slot', payload))


if __name__ == '__main__':
    unittest.main()
