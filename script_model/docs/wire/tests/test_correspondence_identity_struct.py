# -*- coding: utf-8 -*-
"""O-IDENT 结构对应：链指针可解析、链尾、函数根链头、PARAM-SELF 例外。"""
import collections
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import correspondence_map  # noqa: E402
from slice_stage import correspondence_identity_struct as struct  # noqa: E402

SRC = ('function f(c)\n'
       ' local e=Effect.CreateEffect(c)\n'
       ' e:SetType(EFFECT_TYPE_SINGLE)\n'
       'end\n')
CONSTS = frozenset({'EFFECT_TYPE_SINGLE'})
ROOT = '/functions/f'
PTR = '/functions/f/body/body/1/expr'
VALUE = '/functions/f/body/body/0/values/0'


def record(rule, chain):
    return {'obligation': 'O-IDENT',
            'evidence': {'source_ptr': PTR, 'source_sha256': 's'},
            'representations': [{'kind': 'identity_proof', 'payload': {
                'rule_id': rule, 'chain': chain, 'recv_kind': 'Effect'}}]}


def run(rule, chain):
    m = correspondence_map.map_tree(SRC, CONSTS)
    by_ptr = {call['ptr']: call for call in m['calls']}
    valid = struct._valid_pointers(m)
    total = collections.Counter()
    struct._check(record(rule, chain), by_ptr[PTR], valid, 's', total)
    return total


class IdentityStructTests(unittest.TestCase):

    def test_param_self_root_and_tail(self):
        total = run('IR-PARAM-SELF', [ROOT, PTR])
        self.assertEqual(total['struct_ok'], 1, dict(total))

    def test_local_create_chain(self):
        total = run('IR-LOCAL-CREATE', [VALUE, PTR])
        self.assertEqual(total['struct_ok'], 1, dict(total))

    def test_invalid_pointer(self):
        total = run('IR-ALIAS', [ROOT, '/functions/nope/x'])
        self.assertEqual(total['C19_chain_pointer'], 1)

    def test_alias_head_must_be_root(self):
        total = run('IR-ALIAS', [VALUE, PTR])
        self.assertEqual(total['C19_head'], 1)

    def test_non_self_tail_mismatch(self):
        total = run('IR-CHAIN-RECV', [ROOT, VALUE])
        self.assertEqual(total['C19_tail'], 1)

    def test_param_self_tail_exception(self):
        total = run('IR-PARAM-SELF', [ROOT, VALUE])
        self.assertEqual(total['tail_exception'], 1)
        self.assertEqual(total['struct_ok'], 1)


if __name__ == '__main__':
    unittest.main()
