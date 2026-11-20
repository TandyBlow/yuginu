# -*- coding: utf-8 -*-
"""O-DURATION / O-LIMIT 判据：mask、count、code_expr 的通过与失败出口。"""
import collections
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import correspondence_map, correspondence_slots as slots  # noqa: E402

SRC = ('function f(c)\n'
       ' local e=Effect.CreateEffect(c)\n'
       ' e:SetReset(RESET_EVENT+RESETS_STANDARD,3)\n'
       ' e:SetCountLimit(1,0x123)\n'
       ' e:SetCountLimit(2,EFFECT_COUNT_CODE_CHAIN)\n'
       ' e:SetCountLimit(1,id)\n'
       'end\n')
CONSTS = frozenset({'RESET_EVENT', 'RESETS_STANDARD',
                    'EFFECT_COUNT_CODE_CHAIN'})
BASE = '/functions/f/body/body'


def call(ptr):
    mapped = correspondence_map.map_tree(SRC, CONSTS)
    return {item['ptr']: item for item in mapped['calls']}[ptr]


def record(obligation, payload):
    return {'obligation': obligation,
            'evidence': {'source_ptr': payload.pop('_ptr'),
                         'source_sha256': 's'},
            'representations': [{'kind': slots.MAPS[obligation],
                                 'payload': payload}]}


def check(obligation, payload, ptr):
    total = collections.Counter()
    item = record(obligation, dict(payload, _ptr=ptr))
    slots._check(item, call(ptr), CONSTS, 's', total)
    return total


class DurationTests(unittest.TestCase):

    PTR = BASE + '/1/expr'

    def test_clean_mask_and_count(self):
        total = check('O-DURATION', {'mask_members': ['RESET_EVENT',
                                                      'RESETS_STANDARD'],
                                     'count': 3}, self.PTR)
        self.assertEqual(total['content_proven'], 1, dict(total))

    def test_wrong_mask(self):
        total = check('O-DURATION', {'mask_members': ['RESET_EVENT'],
                                     'count': 3}, self.PTR)
        self.assertEqual(total['C12_mask_mismatch'], 1)
        self.assertEqual(total['content_failed'], 1)

    def test_subtraction_is_unjudged(self):
        src = SRC.replace('RESET_EVENT+RESETS_STANDARD,3',
                          'RESET_EVENT+RESETS_STANDARD-RESETS_STANDARD,3')
        mapped = correspondence_map.map_tree(src, CONSTS)
        item = {call['ptr']: call for call in mapped['calls']}[self.PTR]
        total = collections.Counter()
        slots._check(record('O-DURATION', {
            'mask_members': [], '_ptr': self.PTR, 'count': 3}),
            item, CONSTS, 's', total)
        self.assertEqual(total['mask_with_subtraction'], 1)
        self.assertEqual(total['content_unjudged'], 1)

    def test_count_absent(self):
        mapped = correspondence_map.map_tree(
            SRC.replace(',3)', ')'), CONSTS)
        item = {call['ptr']: call for call in mapped['calls']}[self.PTR]
        total = collections.Counter()
        slots._check(record('O-DURATION', {
            'mask_members': ['RESET_EVENT', 'RESETS_STANDARD'],
            '_ptr': self.PTR, 'count': None}), item, CONSTS, 's', total)
        self.assertEqual(total['count_absent_proven'], 1)
        self.assertEqual(total['content_proven'], 1)


class LimitTests(unittest.TestCase):

    def test_clean_literal_code(self):
        total = check('O-LIMIT', {'count': 1, 'code_expr': {
            'value_kind': 'expr', 'ptr': BASE + '/2/expr/args/1',
            'const_ref': None}}, BASE + '/2/expr')
        self.assertEqual(total['content_proven'], 1, dict(total))

    def test_clean_const_code(self):
        total = check('O-LIMIT', {'count': 2, 'code_expr': {
            'value_kind': 'const_ref', 'ptr': BASE + '/3/expr/args/1',
            'const_ref': 'EFFECT_COUNT_CODE_CHAIN'}}, BASE + '/3/expr')
        self.assertEqual(total['content_proven'], 1, dict(total))

    def test_missing_code(self):
        total = check('O-LIMIT', {'count': 1, 'code_expr': None},
                      BASE + '/2/expr')
        self.assertEqual(total['C12_limit_code_missing'], 1)

    def test_wrong_code_kind(self):
        total = check('O-LIMIT', {'count': 2, 'code_expr': {
            'value_kind': 'expr', 'ptr': BASE + '/3/expr/args/1',
            'const_ref': None}}, BASE + '/3/expr')
        self.assertEqual(total['C12_limit_code_kind'], 1)

    def test_count_mismatch(self):
        total = check('O-LIMIT', {'count': 9, 'code_expr': {
            'value_kind': 'expr', 'ptr': BASE + '/2/expr/args/1',
            'const_ref': None}}, BASE + '/2/expr')
        self.assertEqual(total['C12_limit_count_mismatch'], 1)


if __name__ == '__main__':
    unittest.main()
