# -*- coding: utf-8 -*-
"""O-IDENT 本地规则：chain 形状、可见绑定、跨规则未判。"""
import collections
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import correspondence_identity as ident  # noqa: E402
from slice_stage import correspondence_map  # noqa: E402

SRC = ('function f(c)\n'
       ' while cond do\n'
       '  local e1=Effect.CreateEffect(c)\n'
       '  e1:SetType(EFFECT_TYPE_SINGLE)\n'
       ' end\n'
       ' local e1=Effect.CreateEffect(c)\n'
       ' e1:SetCode(EFFECT_SET_ATTACK)\n'
       'end\n')
QUERY = ('function q(c)\n'
         ' local g=Duel.GetMatchingGroup(nil,c,0,0,nil)\n'
         ' g:GetCount()\n'
         'end\n')
CONSTS = frozenset({'EFFECT_TYPE_SINGLE', 'EFFECT_SET_ATTACK'})
TYPE_PTR = '/functions/f/body/body/0/body/body/1/expr'
CODE_PTR = '/functions/f/body/body/2/expr'
INNER_E1 = '/functions/f/body/body/0/body/body/0/values/0'
OUTER_E1 = '/functions/f/body/body/1/values/0'
QUERY_PTR = '/functions/q/body/body/1/expr'
GROUP = '/functions/q/body/body/0/values/0'


def record(ptr, rule, chain):
    return {'obligation': 'O-IDENT',
            'evidence': {'source_ptr': ptr, 'source_sha256': 's'},
            'representations': [{'kind': 'identity_proof', 'payload': {
                'rule_id': rule, 'chain': chain, 'recv_kind': 'Effect'}}]}


def run(src, ptr, record):
    m = correspondence_map.map_tree(src, CONSTS)
    by_ptr = {call['ptr']: call for call in m['calls']}
    defs = collections.defaultdict(list)
    for item in m['locals'] + m['assigns']:
        defs[(item['function'], item['name'])].append(item)
    total = collections.Counter()
    ident._check(record, by_ptr[ptr], defs, by_ptr, 's', total)
    return total


class IdentityTests(unittest.TestCase):

    def test_create_inside_loop_matches_inner_binding(self):
        total = run(SRC, TYPE_PTR, record(
            TYPE_PTR, 'IR-LOCAL-CREATE', [INNER_E1, TYPE_PTR]))
        self.assertEqual(total['proven'], 1, dict(total))

    def test_future_outer_binding_is_mismatch(self):
        total = run(SRC, TYPE_PTR, record(
            TYPE_PTR, 'IR-LOCAL-CREATE', [OUTER_E1, TYPE_PTR]))
        self.assertEqual(total['C14_chain_mismatch'], 1)

    def test_outer_binding_after_loop_is_visible(self):
        total = run(SRC, CODE_PTR, record(
            CODE_PTR, 'IR-LOCAL-CREATE', [OUTER_E1, CODE_PTR]))
        self.assertEqual(total['proven'], 1, dict(total))

    def test_chain_shape(self):
        total = run(SRC, TYPE_PTR, record(
            TYPE_PTR, 'IR-LOCAL-CREATE', [INNER_E1, OUTER_E1, TYPE_PTR]))
        self.assertEqual(total['C14_chain_shape'], 1)

    def test_other_rule_is_out(self):
        total = run(SRC, TYPE_PTR, record(
            TYPE_PTR, 'IR-PARAM-SELF', [INNER_E1, TYPE_PTR]))
        self.assertEqual(total['rule_out:IR-PARAM-SELF'], 1)

    def test_query_binding(self):
        total = run(QUERY, QUERY_PTR, record(
            QUERY_PTR, 'IR-LOCAL-QUERY', [GROUP, QUERY_PTR]))
        self.assertEqual(total['proven'], 1, dict(total))

    def test_query_mismatch(self):
        total = run(QUERY, QUERY_PTR, record(
            QUERY_PTR, 'IR-LOCAL-QUERY',
            ['/functions/q/body/body/0/values/9', QUERY_PTR]))
        self.assertEqual(total['C14_chain_mismatch'], 1)


if __name__ == '__main__':
    unittest.main()
