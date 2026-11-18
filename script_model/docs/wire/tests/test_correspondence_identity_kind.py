# -*- coding: utf-8 -*-
"""O-IDENT recv_kind 可证子集：Effect/Param/EngineNS/Table 与未判规则。"""
import collections
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import correspondence_map  # noqa: E402
from slice_stage import correspondence_identity_kind as kind  # noqa: E402

SRC = ('function f(c,e)\n'
       ' c:IsFaceup()\n'
       ' local e1=Effect.CreateEffect(c)\n'
       ' e1:SetType(EFFECT_TYPE_SINGLE)\n'
       ' getmetatable(c)\n'
       ' bit.band(1,2)\n'
       ' e:GetCode()\n'
       'end\n')
CONSTS = frozenset({'EFFECT_TYPE_SINGLE'})
B = '/functions/f/body/body'
PARAM = B + '/0/expr'
LOCAL = B + '/2/expr'
NS = B + '/3/expr'
TABLE = B + '/4/expr'
HANDLER = B + '/5/expr'


def record(ptr, rule, recv_kind):
    return {'obligation': 'O-IDENT',
            'evidence': {'source_ptr': ptr, 'source_sha256': 's'},
            'representations': [{'kind': 'identity_proof', 'payload': {
                'rule_id': rule, 'chain': [ptr], 'recv_kind': recv_kind}}]}


def run(ptr, rule, recv_kind):
    m = correspondence_map.map_tree(SRC, CONSTS)
    by_ptr = {call['ptr']: call for call in m['calls']}
    defs = collections.defaultdict(list)
    for item in m['locals'] + m['assigns']:
        defs[(item['function'], item['name'])].append(item)
    total = collections.Counter()
    kind._check(record(ptr, rule, recv_kind), by_ptr[ptr], m['functions'],
                defs, by_ptr, total)
    return total


class KindTests(unittest.TestCase):

    def test_local_create_effect(self):
        self.assertEqual(run(LOCAL, 'IR-LOCAL-CREATE', 'Effect')
                         ['kind_proven'], 1)

    def test_local_create_wrong_kind(self):
        self.assertEqual(run(LOCAL, 'IR-LOCAL-CREATE', 'Card')['C21_kind'], 1)

    def test_alias_param(self):
        self.assertEqual(run(PARAM, 'IR-ALIAS', 'Param')['kind_proven'], 1)

    def test_alias_wrong_kind(self):
        self.assertEqual(run(PARAM, 'IR-ALIAS', 'Card')['C21_kind'], 1)

    def test_lib_ns_engine(self):
        self.assertEqual(run(NS, 'IR-LIB-NS', 'EngineNS')['kind_proven'], 1)

    def test_lib_table(self):
        self.assertEqual(run(TABLE, 'IR-LIB-TABLE', 'Table')['kind_proven'], 1)

    def test_param_self_grounded_by_contract_abi(self):
        self.assertEqual(run(PARAM, 'IR-PARAM-SELF', 'Card')
                         ['kind_proven'], 1)

    def test_param_self_wrong_kind(self):
        self.assertEqual(run(PARAM, 'IR-PARAM-SELF', 'Effect')
                         ['C21_kind'], 1)

    def test_param_handler_grounded_by_contract_abi(self):
        self.assertEqual(run(HANDLER, 'IR-PARAM-HANDLER', 'Effect')
                         ['kind_proven'], 1)

    def test_param_handler_wrong_kind(self):
        self.assertEqual(run(HANDLER, 'IR-PARAM-HANDLER', 'Card')
                         ['C21_kind'], 1)


if __name__ == '__main__':
    unittest.main()
