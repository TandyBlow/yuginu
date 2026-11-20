# -*- coding: utf-8 -*-
"""O-IDENT 接收者形态：参数/局部/链式/库名/库表 的语法判定。"""
import collections
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import correspondence_map  # noqa: E402
from slice_stage import correspondence_identity_receiver as recv  # noqa: E402

SRC = ('function f(c,e)\n'
       ' c:IsFaceup()\n'
       ' c.mat_filter(c)\n'
       ' local e1=Effect.CreateEffect(c)\n'
       ' e1:SetType(EFFECT_TYPE_SINGLE)\n'
       ' local g=Duel.GetMatchingGroup(nil,c,0,0,nil)\n'
       ' g:GetCount()\n'
       ' getmetatable(c)\n'
       ' bit.band(1,2)\n'
       'end\n')
CONSTS = frozenset({'EFFECT_TYPE_SINGLE'})
B = '/functions/f/body/body'
P_CALL = B + '/0/expr'
P_FIELD = B + '/1/expr'
CREATE = B + '/2/values/0'
P_LOCAL = B + '/3/expr'
QUERY = B + '/4/values/0'
P_QUERY = B + '/5/expr'
P_NS = B + '/6/expr'
P_TABLE = B + '/7/expr'


def record(ptr, rule):
    return {'obligation': 'O-IDENT',
            'evidence': {'source_ptr': ptr, 'source_sha256': 's'},
            'representations': [{'kind': 'identity_proof', 'payload': {
                'rule_id': rule, 'chain': [ptr], 'recv_kind': 'x'}}]}


def run(ptr, rule):
    m = correspondence_map.map_tree(SRC, CONSTS)
    by_ptr = {call['ptr']: call for call in m['calls']}
    defs = collections.defaultdict(list)
    for item in m['locals'] + m['assigns']:
        defs[(item['function'], item['name'])].append(item)
    total = collections.Counter()
    recv._check(record(ptr, rule), by_ptr[ptr], m['functions'], defs, total)
    return total


class ReceiverTests(unittest.TestCase):

    def test_param_call(self):
        self.assertEqual(run(P_CALL, 'IR-PARAM-SELF')['receiver_proven'], 1)

    def test_param_field_call(self):
        self.assertEqual(run(P_FIELD, 'IR-ALIAS')['receiver_proven'], 1)

    def test_local_create(self):
        self.assertEqual(run(P_LOCAL, 'IR-LOCAL-CREATE')['receiver_proven'], 1)

    def test_local_query(self):
        self.assertEqual(run(P_QUERY, 'IR-LOCAL-QUERY')['receiver_proven'], 1)

    def test_lib_ns_bare(self):
        self.assertEqual(run(P_NS, 'IR-LIB-NS')['receiver_proven'], 1)

    def test_lib_table(self):
        self.assertEqual(run(P_TABLE, 'IR-LIB-TABLE')['receiver_proven'], 1)

    def test_param_rule_on_local_is_failure(self):
        self.assertEqual(run(P_LOCAL, 'IR-PARAM-SELF')['C20_receiver_param'], 1)

    def test_local_rule_on_param_is_failure(self):
        self.assertEqual(run(P_CALL, 'IR-LOCAL-CREATE')['C20_receiver_local'], 1)

    def test_chain_rule_on_name_is_failure(self):
        self.assertEqual(run(P_QUERY, 'IR-CHAIN-RECV')['C20_receiver_form'], 1)

    def test_lib_table_on_local_is_unjudged(self):
        self.assertEqual(run(P_QUERY, 'IR-LIB-TABLE')['lib_local_receiver'], 1)


if __name__ == '__main__':
    unittest.main()
