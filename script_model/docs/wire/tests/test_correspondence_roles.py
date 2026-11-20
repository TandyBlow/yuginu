# -*- coding: utf-8 -*-
"""角色族判据：handler 的 definition/params 与 value 的 expr_kind/parent。"""
import collections
import pathlib
import sys
import tempfile
import unittest
import zipfile

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import correspondence_map  # noqa: E402
from slice_stage import correspondence_roles_check as check  # noqa: E402

SRC = ('function f(c)\n'
       ' local e=Effect.CreateEffect(c)\n'
       ' e:SetCondition(cond)\n'
       ' e:SetTarget(hnd)\n'
       ' e:SetValue(MODE)\n'
       'end\n'
       'function cond(e,c) return true end\n'
       'function hnd(e,tp) return end\n')
CONSTS = frozenset({'MODE'})
PATH = 'script/c1.lua'
SHA = 's'
BASE = '/functions/f/body/body'


def mapped():
    return correspondence_map.map_tree(SRC, CONSTS)


def call(ptr):
    return {item['ptr']: item for item in mapped()['calls']}[ptr]


def row(ptr):
    return {'ptr': ptr, 'translation': [
        {'obligation': 'O-REPR-STRUCT', 'id': f'{PATH}#{ptr}#O-REPR-STRUCT'}]}


def handler(ptr, function, params):
    return {'obligation': 'O-CONDITION',
            'evidence': {'source_ptr': ptr, 'source_sha256': SHA},
            'representations': [{'kind': 'handler_function', 'payload': {
                'definition': {'function': function, 'path': PATH,
                               'script_sha256': SHA},
                'params': params, 'body_domain_id': None}}]}


def value(ptr):
    return {'obligation': 'O-OPERATION',
            'evidence': {'source_ptr': ptr, 'source_sha256': SHA},
            'representations': [{'kind': 'value_expression', 'payload': {
                'expr_kind': 'const_ref', 'const_ref': 'MODE', 'name': None,
                'note': None,
                'parent_struct': {'key': f'{PATH}#{ptr}#O-REPR-STRUCT',
                                  'slot_ptr': f'{ptr}/args/0'}}}]}


def run(record, ptr):
    total = collections.Counter()
    m = mapped()
    check.check_record(record, row(ptr), call(ptr), m['functions'], PATH,
                       SHA, total)
    return total


LIB = 'Auxiliary={}\naux=Auxiliary\nfunction Auxiliary.f(e,c)\nend\n'


def library():
    with tempfile.TemporaryDirectory() as root:
        target = pathlib.Path(root) / 's.zip'
        with zipfile.ZipFile(target, 'w') as archive:
            archive.writestr('script/utility.lua', LIB)
        with zipfile.ZipFile(target) as archive:
            return check.library_index(archive)


def run_library(function, params, definition_path=None, source_name='f'):
    index = library()
    sha = index['files']['script/utility.lua']['sha']
    src = f'function f()\n e:SetCost(aux.{source_name})\nend\n'
    m = correspondence_map.map_tree(src, CONSTS)
    item = m['calls'][0]
    record = handler(item['ptr'], function, params)
    payload = record['representations'][0]['payload']
    payload['definition']['path'] = definition_path or 'script/utility.lua'
    payload['definition']['script_sha256'] = sha
    total = collections.Counter()
    check.check_record(record, row(item['ptr']), item, m['functions'], PATH,
                       SHA, total, index)
    return total


class RoleTests(unittest.TestCase):

    def test_handler_clean(self):
        total = run(handler(BASE + '/1/expr', 'cond', ['e', 'c']),
                    BASE + '/1/expr')
        self.assertEqual(total['content_proven'], 1, dict(total))

    def test_handler_wrong_name(self):
        total = run(handler(BASE + '/1/expr', 'other', ['e', 'c']),
                    BASE + '/1/expr')
        self.assertEqual(total['C13_definition_name'], 1)
        self.assertEqual(total['content_failed'], 1)

    def test_handler_wrong_params(self):
        total = run(handler(BASE + '/2/expr', 'hnd', ['e']), BASE + '/2/expr')
        self.assertEqual(total['C13_params'], 1)

    def test_external_handler_unjudged(self):
        src = ('function f()\n e:SetCost(aux.X)\nend\n')
        m = correspondence_map.map_tree(src, CONSTS)
        item = m['calls'][0]
        total = collections.Counter()
        check.check_record(handler(item['ptr'], 'aux.X', []),
                           row(item['ptr']), item, m['functions'], PATH,
                           SHA, total)
        self.assertEqual(total['handler_external'], 1)
        self.assertEqual(total['content_unjudged'], 1)

    def test_value_clean(self):
        total = run(value(BASE + '/3/expr'), BASE + '/3/expr')
        self.assertEqual(total['content_proven'], 1, dict(total))

    def test_value_wrong_kind(self):
        record = value(BASE + '/3/expr')
        record['representations'][0]['payload']['expr_kind'] = 'expr'
        total = run(record, BASE + '/3/expr')
        self.assertEqual(total['C13_expr_kind'], 1)

    def test_value_missing_parent(self):
        record = value(BASE + '/3/expr')
        record['representations'][0]['payload']['parent_struct'] = None
        total = run(record, BASE + '/3/expr')
        self.assertEqual(total['C13_parent_missing'], 1)

    def test_library_handler_clean(self):
        total = run_library('Auxiliary.f', ['e', 'c'])
        self.assertEqual(total['content_proven'], 1, dict(total))
        self.assertEqual(total['handler_library'], 1)

    def test_library_handler_wrong_params(self):
        self.assertEqual(run_library('Auxiliary.f', ['e'])['C13_params'], 1)

    def test_library_handler_wrong_path(self):
        total = run_library('Auxiliary.f', ['e', 'c'], definition_path=PATH)
        self.assertEqual(total['C13_definition_path'], 1)

    def test_library_handler_absent(self):
        total = run_library('Auxiliary.nope', [], source_name='nope')
        self.assertEqual(total['handler_library_absent'], 1)
        self.assertEqual(total['content_unjudged'], 1)


if __name__ == '__main__':
    unittest.main()
