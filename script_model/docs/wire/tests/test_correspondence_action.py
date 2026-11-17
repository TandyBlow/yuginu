# -*- coding: utf-8 -*-
"""O-ACTION：合同终点 id、实参、表外终点三类判定。"""
import collections
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import correspondence_action as action  # noqa: E402
from slice_stage import correspondence_data, correspondence_map  # noqa: E402

CONTRACT = DOCS / 'closure_contract/primitive_contract.json'
SRC = ('function f(c)\n'
       ' local tp=1\n'
       ' Duel.PayLPCost(tp,1000)\n'
       'end\n')
OUT = SRC.replace('Duel.PayLPCost', 'Duel.GetLocationCount')
PTR = '/functions/f/body/body/1/expr'


def payload(literal=1000, primitive='PC-DUEL-PAYLPCOST'):
    return {'primitive_id': primitive, 'effect_note': 'x', 'reason': None,
            'args': [{'slot': 0, 'value_kind': 'name', 'literal': 'tp',
                      'ptr': PTR + '/args/0'},
                     {'slot': 1, 'value_kind': 'lit', 'literal': literal,
                      'ptr': PTR + '/args/1'}]}


def record(pay):
    return {'obligation': 'O-ACTION',
            'evidence': {'source_ptr': PTR, 'source_sha256': 's'},
            'representations': [{'kind': 'action_ref', 'payload': pay}]}


def run(src, pay):
    maps = correspondence_data.contract_all_endpoints(str(CONTRACT))
    m = correspondence_map.map_tree(src, frozenset())
    call = {item['ptr']: item for item in m['calls']}[PTR]
    total = collections.Counter()
    action._check(record(pay), call, maps, 's', total)
    return total


class ActionTests(unittest.TestCase):

    def test_clean(self):
        total = run(SRC, payload())
        self.assertEqual(total['content_proven'], 1, dict(total))

    def test_wrong_primitive(self):
        total = run(SRC, payload(primitive='PC-SET-TYPE'))
        self.assertEqual(total['C17_primitive'], 1)

    def test_wrong_literal(self):
        total = run(SRC, payload(literal=2000))
        self.assertEqual(total['C8_arg_literal_mismatch'], 1)
        self.assertEqual(total['content_failed'], 1)

    def test_endpoint_outside_contract(self):
        total = run(OUT, payload())
        self.assertEqual(total['action_endpoint_out'], 1)


if __name__ == '__main__':
    unittest.main()
