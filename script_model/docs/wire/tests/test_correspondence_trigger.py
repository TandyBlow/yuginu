# -*- coding: utf-8 -*-
"""O-TRIGGER 码槽：code 与 effect_type 的通过/失败出口。"""
import collections
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import correspondence_map  # noqa: E402
from slice_stage import correspondence_trigger as trig  # noqa: E402

SRC = ('function f(c)\n'
       ' local e=Effect.CreateEffect(c)\n'
       ' e:SetType(EFFECT_TYPE_SINGLE)\n'
       ' e:SetCode(EVENT_SUMMON_SUCCESS)\n'
       ' c:RegisterEffect(e)\n'
       'end\n')
NUM = SRC.replace('EVENT_SUMMON_SUCCESS', '1234')
CONSTS = frozenset({'EFFECT_TYPE_SINGLE', 'EVENT_SUMMON_SUCCESS'})
PTR = '/functions/f/body/body/2/expr'


def record(effect_type, code):
    return {'obligation': 'O-TRIGGER',
            'evidence': {'source_ptr': PTR, 'source_sha256': 's'},
            'representations': [{'kind': 'code_slot', 'payload': {
                'effect_type': effect_type, 'code': code,
                'code_class': 'event_trigger',
                'assembly_ctx': {'property_flags': [], 'range': None,
                                 'target_range': None}}}]}


def run(src, effect_type, code):
    m = correspondence_map.map_tree(src, CONSTS)
    by_ptr = {call['ptr']: call for call in m['calls']}
    total = collections.Counter()
    trig._check(record(effect_type, code), by_ptr[PTR], m['calls'], 's', total)
    return total


class TriggerTests(unittest.TestCase):

    def test_clean(self):
        total = run(SRC, 'EFFECT_TYPE_SINGLE', 'EVENT_SUMMON_SUCCESS')
        self.assertEqual(total['content_proven'], 1, dict(total))

    def test_wrong_code(self):
        total = run(SRC, 'EFFECT_TYPE_SINGLE', 'EVENT_TO_GRAVE')
        self.assertEqual(total['C16_code'], 1)
        self.assertEqual(total['content_failed'], 1)

    def test_wrong_effect_type(self):
        total = run(SRC, 'EFFECT_TYPE_FIELD', 'EVENT_SUMMON_SUCCESS')
        self.assertEqual(total['C16_effect_type'], 1)

    def test_numeric_code(self):
        total = run(NUM, 'EFFECT_TYPE_SINGLE', '1234')
        self.assertEqual(total['content_proven'], 1, dict(total))


if __name__ == '__main__':
    unittest.main()
