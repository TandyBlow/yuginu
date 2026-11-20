# -*- coding: utf-8 -*-
"""O-REG 生命周期：注册指针、创建绑定、source_candidates、assembly 键。"""
import collections
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import correspondence_lifecycle as life  # noqa: E402
from slice_stage import correspondence_map  # noqa: E402

SRC = ('function f(c)\n'
       ' local e=Effect.CreateEffect(c)\n'
       ' e:SetType(EFFECT_TYPE_SINGLE)\n'
       ' e:SetCode(EVENT_SUMMON_SUCCESS)\n'
       ' c:RegisterEffect(e)\n'
       'end\n')
CONSTS = frozenset({'EFFECT_TYPE_SINGLE', 'EVENT_SUMMON_SUCCESS'})
PATH = 'script/c1.lua'
BASE = '/functions/f/body/body'
E = BASE + '/0/values/0'
T = BASE + '/1/expr'
C = BASE + '/2/expr'
R = BASE + '/3/expr'


def payload(assembly=None, creation=None, arg_ptr=None, candidates=None):
    return {
        'assembly': assembly if assembly is not None else [
            f'{PATH}#{T}#O-DECL-ATTR', f'{PATH}#{C}#O-DECL-ATTR'],
        'creation': {'call_ptr': creation or E, 'owner_kind': 'Card',
                     'source_candidates': candidates if candidates is not None
                     else [{'ptr': E, 'verdict': 'used', 'reason': 'x'}]},
        'registration': {'call_ptr': R, 'arg_ptr': arg_ptr or R + '/args/0',
                         'receiver_kind': 'Card'},
        'runtime_context': {'owner': 'e', 'range': None}}


def record(pay):
    return {'obligation': 'O-REG',
            'evidence': {'source_ptr': '/effects/0', 'source_sha256': 's'},
            'representations': [{'kind': 'lifecycle_record', 'payload': pay}]}


def run(pay):
    m = correspondence_map.map_tree(SRC, CONSTS)
    by_ptr = {call['ptr']: call for call in m['calls']}
    defs = collections.defaultdict(list)
    for item in m['locals'] + m['assigns']:
        defs[(item['function'], item['name'])].append(item)
    total = collections.Counter()
    life._check(record(pay), by_ptr[R], PATH, defs, by_ptr, 's', total)
    return total


class LifecycleTests(unittest.TestCase):

    def test_clean(self):
        total = run(payload())
        self.assertEqual(total['content_proven'], 1, dict(total))
        self.assertEqual(total['assembly_keys'], 2)

    def test_wrong_arg_ptr(self):
        total = run(payload(arg_ptr='/x'))
        self.assertEqual(total['C15_arg_ptr'], 1)

    def test_creation_mismatch(self):
        total = run(payload(creation=T))
        self.assertEqual(total['C15_creation_mismatch'], 1)

    def test_source_candidates_not_used(self):
        total = run(payload(candidates=[
            {'ptr': E, 'verdict': 'rejected', 'reason': 'x'}]))
        self.assertEqual(total['C15_source_candidates'], 1)

    def test_assembly_key_wrong_receiver(self):
        total = run(payload(assembly=[f'{PATH}#{R}#O-DECL-ATTR']))
        self.assertEqual(total['C15_assembly_key'], 1)
        self.assertEqual(total['content_failed'], 1)

    def test_assembly_key_wrong_path(self):
        total = run(payload(assembly=['other/c2.lua#%s#O-DECL-ATTR' % T]))
        self.assertEqual(total['C15_assembly_key'], 1)


if __name__ == '__main__':
    unittest.main()
