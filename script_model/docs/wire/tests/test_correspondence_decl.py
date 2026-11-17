# -*- coding: utf-8 -*-
"""O-DECL-ATTR 判据：实参、parent_struct、effect_binding 三类出口。"""
import collections
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import correspondence_decl as decl  # noqa: E402
from slice_stage import correspondence_map  # noqa: E402

SRC = ('function f(c)\n'
       ' local e1=Effect.CreateEffect(c)\n'
       ' e1:SetType(EFFECT_TYPE_SINGLE)\n'
       ' local e1b=e1:Clone()\n'
       ' e1b:SetCode(EFFECT_SET_ATTACK)\n'
       'end\n')
CONSTS = frozenset({'EFFECT_TYPE_SINGLE', 'EFFECT_SET_ATTACK'})
PATH = 'script/c1.lua'
BASE = '/functions/f/body/body'
TYPE_PTR = f'{BASE}/1/expr'
CODE_PTR = f'{BASE}/3/expr'
E1 = f'{BASE}/0/values/0'
E1B = f'{BASE}/2/values/0'


def records():
    def rec(ptr, const, binding, parent=True):
        arg = {'value_kind': 'const_ref', 'literal': None,
               'const_ref': const, 'name': None, 'parent_struct': None}
        if parent:
            arg['parent_struct'] = {
                'key': f'{PATH}#{ptr}#O-REPR-STRUCT',
                'slot_ptr': f'{ptr}/args/0'}
        return {'obligation': 'O-DECL-ATTR',
                'evidence': {'source_ptr': ptr, 'source_sha256': 's'},
                'representations': [{'kind': 'decl_slot', 'payload': {
                    'role': 'r', 'effect_binding': binding, 'arg': arg}}]}
    return {TYPE_PTR: rec(TYPE_PTR, 'EFFECT_TYPE_SINGLE', E1),
            CODE_PTR: rec(CODE_PTR, 'EFFECT_SET_ATTACK', E1B)}


def rows():
    out = {}
    for ptr in (TYPE_PTR, CODE_PTR):
        out[ptr] = {'ptr': ptr, 'translation': [
            {'obligation': 'O-REPR-STRUCT',
             'id': f'{PATH}#{ptr}#O-REPR-STRUCT'}]}
    return out


def run(record, ptr=TYPE_PTR, total=None):
    total = total or collections.Counter()
    mapped = correspondence_map.map_tree(SRC, CONSTS)
    by_ptr = {call['ptr']: call for call in mapped['calls']}
    defs = collections.defaultdict(list)
    for item in mapped['locals'] + mapped['assigns']:
        defs[(item['function'], item['name'])].append(item)
    decl._check_record(record, rows()[ptr], by_ptr[ptr], defs, by_ptr, 's',
                       total)
    return total


class DeclCheckTests(unittest.TestCase):

    def test_clean_records(self):
        for ptr, record in records().items():
            total = run(record, ptr)
            self.assertEqual(total['content_proven'], 1, dict(total))

    def test_later_declaration_binding_is_mismatch(self):
        record = records()[CODE_PTR]
        record['representations'][0]['payload']['effect_binding'] = E1
        total = run(record, CODE_PTR)
        self.assertEqual(total['C10_binding_mismatch'], 1)
        self.assertEqual(total['content_failed'], 1)

    def test_dot_call_decl(self):
        src = ('function f(c)\n'
               ' local e1=Effect.CreateEffect(c)\n'
               ' e1.SetCode(EFFECT_X)\n'
               'end\n')
        mapped = correspondence_map.map_tree(src, frozenset({'EFFECT_X'}))
        call = next(item for item in mapped['calls']
                    if item['method'] == 'SetCode')
        self.assertEqual((call['shape'], call['receiver_kind'], call['method']),
                         ('field_call', 'name', 'SetCode'))
        ptr = call['ptr']
        record = {'obligation': 'O-DECL-ATTR',
                  'evidence': {'source_ptr': ptr, 'source_sha256': 's'},
                  'representations': [{'kind': 'decl_slot', 'payload': {
                      'role': 'r', 'effect_binding': f'{BASE}/0/values/0',
                      'arg': {'value_kind': 'const_ref', 'const_ref': 'EFFECT_X',
                              'parent_struct': {
                                  'key': f'{PATH}#{ptr}#O-REPR-STRUCT',
                                  'slot_ptr': f'{ptr}/args/0'}}}}]}
        defs = collections.defaultdict(list)
        for item in mapped['locals'] + mapped['assigns']:
            defs[(item['function'], item['name'])].append(item)
        row = {'translation': [{'obligation': 'O-REPR-STRUCT',
                                'id': f'{PATH}#{ptr}#O-REPR-STRUCT'}]}
        total = collections.Counter()
        decl._check_record(record, row, call, defs,
                           {item['ptr']: item for item in mapped['calls']},
                           's', total)
        self.assertEqual(total['content_proven'], 1, dict(total))

    def test_chain_call_arg_only(self):
        src = 'function f(c)\n aux.X(c):SetValue(1)\nend\n'
        mapped = correspondence_map.map_tree(src, frozenset())
        call = next(item for item in mapped['calls']
                    if item['method'] == 'SetValue')
        ptr = call['ptr']
        self.assertEqual(call['receiver_kind'], 'call')
        record = {'obligation': 'O-DECL-ATTR',
                  'evidence': {'source_ptr': ptr, 'source_sha256': 's'},
                  'representations': [{'kind': 'decl_slot', 'payload': {
                      'role': 'r', 'effect_binding': None,
                      'arg': {'value_kind': 'lit', 'literal': 1,
                              'parent_struct': {
                                  'key': f'{PATH}#{ptr}#O-REPR-STRUCT',
                                  'slot_ptr': f'{ptr}/args/0'}}}}]}
        row = {'translation': [{'obligation': 'O-REPR-STRUCT',
                                'id': f'{PATH}#{ptr}#O-REPR-STRUCT'}]}
        total = collections.Counter()
        decl._check_record(record, row, call, collections.defaultdict(list),
                           {item['ptr']: item for item in mapped['calls']},
                           's', total)
        self.assertEqual(total['arg_proven'], 1, dict(total))
        self.assertEqual(total['binding_null'], 1)
        self.assertEqual(total['content_unjudged'], 1)

    def test_null_binding_is_unjudged(self):
        record = records()[TYPE_PTR]
        record['representations'][0]['payload']['effect_binding'] = None
        total = run(record)
        self.assertEqual(total['binding_null'], 1)
        self.assertEqual(total['content_unjudged'], 1)

    def test_wrong_const(self):
        record = records()[TYPE_PTR]
        record['representations'][0]['payload']['arg']['const_ref'] = 'OTHER'
        total = run(record)
        self.assertEqual(total['C9_arg_const_mismatch'], 1)

    def test_missing_parent_struct(self):
        record = records()[TYPE_PTR]
        record['representations'][0]['payload']['arg']['parent_struct'] = None
        total = run(record)
        self.assertEqual(total['C9_parent_missing'], 1)


if __name__ == '__main__':
    unittest.main()
