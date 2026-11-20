# -*- coding: utf-8 -*-
"""`/effects/N` 行：创建/克隆来源、clone_of、span、非直接创建未判。"""
import collections
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import correspondence_effects as effects  # noqa: E402
from slice_stage import correspondence_map  # noqa: E402

SRC = ('function f(c)\n'
       ' local e=Effect.CreateEffect(c)\n'
       ' e:SetType(EFFECT_TYPE_SINGLE)\n'
       ' c:RegisterEffect(e)\n'
       ' local e2=e:Clone()\n'
       ' c:RegisterEffect(e2)\n'
       'end\n')
CONSTS = frozenset({'EFFECT_TYPE_SINGLE'})
BASE = '/functions/f/body/body'
CREATE = BASE + '/0/values/0'
CLONE = BASE + '/3/values/0'


def row(origin, candidate, span, clone_of=None):
    return {'ptr': '/effects/0', 'origin': origin,
            'source_candidates': [candidate], 'span': span,
            'clone_of': clone_of}


def run(record):
    m = correspondence_map.map_tree(SRC, CONSTS)
    by_ptr = {call['ptr']: call for call in m['calls']}
    total = collections.Counter()
    effects._check_row(record, by_ptr, total)
    return total


class EffectsTests(unittest.TestCase):

    def test_clean_create(self):
        total = run(row('create', CREATE, 2))
        self.assertEqual(total['effects_proven'], 1, dict(total))

    def test_clean_clone(self):
        total = run(row('clone', CLONE, 5, {'node': 'Name', 'id': 'e'}))
        self.assertEqual(total['effects_proven'], 1, dict(total))

    def test_wrong_clone_of(self):
        total = run(row('clone', CLONE, 5, {'node': 'Name', 'id': 'x'}))
        self.assertEqual(total['C18_clone_of'], 1)

    def test_wrong_span(self):
        total = run(row('create', CREATE, 6))
        self.assertEqual(total['C18_span'], 1)

    def test_non_direct_creation_unjudged(self):
        total = run(row('create', CLONE, 5))
        self.assertEqual(total['creation_not_direct'], 1)
        self.assertEqual(total['effects_unjudged'], 1)

    def test_candidate_count(self):
        record = row('create', CREATE, 2)
        record['source_candidates'] = []
        total = run(record)
        self.assertEqual(total['C18_candidate_count'], 1)


if __name__ == '__main__':
    unittest.main()
