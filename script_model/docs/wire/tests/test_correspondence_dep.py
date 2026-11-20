# -*- coding: utf-8 -*-
"""全池 O-DEP 判据：记录缺失/目标错/实参错各自命中对应出口。"""
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import correspondence_dep_check as dep  # noqa: E402

PTR = '/functions/f/body/body/0/expr'
CALL = {'ptr': PTR, 'method': 'SetValue', 'shape': 'invoke',
        'args': [{'value_kind': 'lit', 'literal': 7}]}


def record(primitive='PC-SET-VALUE', literal=7, ptr=PTR):
    return {'obligation': 'O-DEP',
            'evidence': {'source_ptr': PTR, 'source_sha256': 's'},
            'representations': [{'kind': 'dep_record', 'payload': {
                'target': {'primitive_id': primitive, 'ref_kind': 'primitive',
                           'domain_id': None},
                'args': [{'slot': 0, 'value_kind': 'lit', 'literal': literal,
                          'ptr': PTR + '/args/0'}]}}]}


def run(records, totals=None):
    totals = totals or __import__('collections').Counter()
    entry = {'id': 'PC-SET-VALUE', 'kind': 'engine_assembly',
             'domain_id': None}
    dep.check_call(CALL, entry, True, records, totals, 's')
    return totals


class DepCheckTests(unittest.TestCase):

    def test_clean_call(self):
        totals = run([record()])
        self.assertEqual(totals['content_proven'], 1)
        self.assertEqual(totals['checked'], 1)

    def test_missing_record(self):
        self.assertEqual(run([])['C8_dep_absent'], 1)

    def test_wrong_target(self):
        self.assertEqual(run([record(primitive='PC-SET-TYPE')])
                         ['C8_endpoint_mismatch'], 1)

    def test_wrong_literal(self):
        self.assertEqual(run([record(literal=8)])['C8_arg_literal_mismatch'], 1)

    def test_nil_literal_clean(self):
        call = {'ptr': PTR, 'method': 'SetValue', 'shape': 'invoke',
                'args': [{'value_kind': 'lit', 'literal': None}]}
        entry = {'id': 'PC-SET-VALUE', 'kind': 'engine_assembly',
                 'domain_id': None}
        totals = __import__('collections').Counter()
        dep.check_call(call, entry, True, [record(literal=None)], totals, 's')
        self.assertEqual(totals['content_proven'], 1)

    def test_wrong_string_literal(self):
        call = {'ptr': PTR, 'method': 'SetValue', 'shape': 'invoke',
                'args': [{'value_kind': 'lit', 'literal': 'Equal'}]}
        entry = {'id': 'PC-SET-VALUE', 'kind': 'engine_assembly',
                 'domain_id': None}
        totals = __import__('collections').Counter()
        dep.check_call(call, entry, True, [record(literal='Unequal')],
                       totals, 's')
        self.assertEqual(totals['C8_arg_literal_mismatch'], 1)

    def test_wrong_arg_ptr(self):
        bad = record()
        bad['representations'][0]['payload']['args'][0]['ptr'] = '/x'
        self.assertEqual(run([bad])['C8_arg_ptr_mismatch'], 1)

    def test_duplicate_record(self):
        self.assertEqual(run([record(), record()])['C8_dep_multiple'], 1)


if __name__ == '__main__':
    unittest.main()
