# -*- coding: utf-8 -*-
"""切片 S 的对应判据：干净输入全通过，五类造错各自被对应出口捕获。

本测试不依赖账本/交付产物：源码、账本行、交付记录都是本文件构造的最小样例。
"""
import hashlib
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import (correspondence_checks, correspondence_controls,  # noqa: E402
                         correspondence_reverse, correspondence_source)

SRC = """function c1.f(c)
  local e=Effect.CreateEffect(c)
  e:SetType(EFFECT_TYPE_SINGLE)
  e:SetCode(0x4)
  return e
end
"""
SHA = hashlib.sha256(SRC.encode('utf-8')).hexdigest()
ENDPOINTS = {'SetType': 'PC-SET-TYPE', 'SetCode': 'PC-SET-CODE'}
CONSTS = frozenset({'EFFECT_TYPE_SINGLE'})


def _id(ptr, obligation):
    return f"script/c1.lua#{ptr}#{obligation}"


def _row(ptr, kind, span, method=None, receiver=None, obligations=()):
    return {'path': 'script/c1.lua', 'ptr': ptr, 'node_kind': kind,
            'span': span, 'source_sha256': SHA,
            'function': 'c1.f' if kind in ('LocalAssign', 'ReturnStep', 'Invoke')
                        else None,
            'callee': {'form': 'field', 'receiver_lexical': receiver,
                       'method': method},
            'obligations': list(obligations),
            'translation': [{'obligation': name, 'id': _id(ptr, name)}
                            for name in obligations]}


def _record(ptr, obligation, kind, payload):
    return {'id': _id(ptr, obligation), 'obligation': obligation,
            'evidence': {'source_ptr': ptr, 'source_sha256': SHA},
            'representations': [{'kind': kind, 'payload': payload}]}


def _dep(ptr, primitive, args):
    return _record(ptr, 'O-DEP', 'dep_record', {
        'target': {'primitive_id': primitive, 'ref_kind': 'primitive',
                   'domain_id': None},
        'args': [{'slot': index, 'value_kind': kind, 'literal': literal,
                  'ptr': f'{ptr}/args/{index}'}
                 for index, (kind, literal) in enumerate(args)]})


def _struct(ptr, method):
    return _record(ptr, 'O-REPR-STRUCT', 'struct_slot', {
        'node_kind': 'Invoke', 'name': method,
        'child_keys': ['obj', 'method', 'args'], 'op': None,
        'literal': None, 'const_ref': None})


def build():
    base = '/functions/c1.f/body/body'
    rows = [_row(f'{base}/0', 'LocalAssign', 2),
            _row(f'{base}/1/expr', 'Invoke', 3, 'SetType', 'e',
                 ['O-REPR-STRUCT', 'O-DEP']),
            _row(f'{base}/2/expr', 'Invoke', 4, 'SetCode', 'e',
                 ['O-REPR-STRUCT', 'O-DEP']),
            _row(f'{base}/3', 'ReturnStep', 5)]
    records = [
        _struct(f'{base}/1/expr', 'SetType'),
        _struct(f'{base}/2/expr', 'SetCode'),
        _dep(f'{base}/1/expr', 'PC-SET-TYPE', [('const_ref', 'EFFECT_TYPE_SINGLE')]),
        _dep(f'{base}/2/expr', 'PC-SET-CODE', [('lit', 4)]),
    ]
    return rows, records, f'{base}'


def model():
    slice_result = correspondence_source.slice_of(SRC, CONSTS)
    rows, records, base = build()
    calls, anchors = correspondence_checks.check_calls(
        slice_result, rows, records, ENDPOINTS, SHA)
    return {'paths': ['script/c1.lua'],
            'sources': {'script/c1.lua': {'src': SRC, 'sha256': SHA}},
            'ledger': {'script/c1.lua': rows},
            'records': {'script/c1.lua': records},
            'endpoints': ENDPOINTS, 'consts': CONSTS,
            'slices': {'script/c1.lua': slice_result},
            'baseline': {'script/c1.lua': calls},
            'anchors': anchors, 'base': base}


class SliceSourceTests(unittest.TestCase):

    def test_in_scope_calls_and_args(self):
        result = correspondence_source.slice_of(SRC, CONSTS)
        self.assertEqual([call['method'] for call in result['calls']],
                         ['SetType', 'SetCode'])
        self.assertEqual(result['calls'][0]['args'][0]['value_kind'],
                         'const_ref')
        self.assertEqual(result['calls'][1]['args'][0],
                         {'value_kind': 'lit', 'literal': 4})
        self.assertEqual(len(result['anchors']), 2)

    def test_control_flow_function_is_out_of_scope(self):
        result = correspondence_source.slice_of(
            'function f() if x then y:m() end end\n', CONSTS)
        self.assertFalse(result['blocks'][0]['in_scope'])
        self.assertEqual(result['calls'], [])

    def test_duplicate_function_name_is_ambiguous(self):
        result = correspondence_source.slice_of(
            'function f()\n y:m()\nend\nfunction f()\n y:n()\nend\n', CONSTS)
        self.assertEqual({block['reason'] for block in result['blocks']},
                         {'duplicate_function_name'})

    def test_identical_adjacent_calls_are_swap_ambiguous(self):
        result = correspondence_source.slice_of(
            'function f()\n y:m(1) y:m(1)\nend\n', CONSTS)
        self.assertEqual(len(correspondence_source.swap_ambiguous(
            result['calls'])), 2)


class CleanRunTests(unittest.TestCase):

    def test_all_checks_pass(self):
        data = model()
        self.assertEqual((data['anchors']['needed'], data['anchors']['ok'],
                          data['anchors']['failures']), (2, 2, {}))
        for call in data['baseline']['script/c1.lua']:
            self.assertEqual((call['correspondence'], call['content']),
                             ('proven', 'proven'), call)

    def test_reverse_covers_every_row(self):
        data = model()
        reverse = correspondence_reverse.check_reverse(
            data['slices']['script/c1.lua'], data['ledger']['script/c1.lua'],
            {call['ptr'] for call in data['slices']['script/c1.lua']['calls']})
        self.assertEqual(reverse['matched'], 2)
        self.assertEqual(reverse['unattributed'], [])


class RecordReverseTests(unittest.TestCase):

    def test_records_match_ledger(self):
        rows, records, _base = build()
        rev = correspondence_reverse.check_records(rows, records)
        self.assertEqual(rev['unmatched'], [])
        self.assertEqual(rev['mismatched'], [])
        self.assertEqual(rev['matched'], 4)

    def test_fabricated_record_is_flagged(self):
        rows, records, _base = build()
        fake = _record('/FORGED', 'O-REPR-STRUCT', 'struct_slot', {})
        fake['id'] = 'script/c1.lua#/FORGED#O-REPR-STRUCT'
        rev = correspondence_reverse.check_records(rows, records + [fake])
        self.assertEqual(len(rev['unmatched']), 1)
        self.assertIn('C11_record_without_row',
                      rev['unmatched'][0]['exits'])

    def test_record_ptr_mismatch_is_flagged(self):
        rows, records, _base = build()
        records[0]['evidence']['source_ptr'] = '/FORGED'
        rev = correspondence_reverse.check_records(rows, records)
        self.assertEqual(len(rev['mismatched']), 1)
        self.assertIn('C11_record_ptr_mismatch',
                      rev['mismatched'][0]['exits'])


class NegativeControlTests(unittest.TestCase):

    def test_all_controls_are_caught(self):
        report = {item['class']: item for item in
                  correspondence_controls.run_controls(model())}
        self.assertEqual(len(report), 12)
        for item in report.values():
            if item['detail'] == 'no_fixture':
                continue
            self.assertTrue(item['caught'], item)

    def test_missing_struct_record_is_attributed(self):
        data = model()
        rows, records, base = build()
        records = [rec for rec in records if rec['obligation'] != 'O-REPR-STRUCT'
                   or rec['evidence']['source_ptr'] != f'{base}/1/expr']
        calls, _ = correspondence_checks.check_calls(
            data['slices']['script/c1.lua'], rows, records, ENDPOINTS, SHA)
        self.assertIn('C6_record_absent', calls[0]['exits'])
        self.assertEqual(calls[0]['content'], 'failed')

    def test_wrong_receiver_disproves_correspondence(self):
        data = model()
        rows, records, base = build()
        rows[1]['callee']['receiver_lexical'] = 'other'
        calls, _ = correspondence_checks.check_calls(
            data['slices']['script/c1.lua'], rows, records, ENDPOINTS, SHA)
        self.assertIn('C4_receiver_mismatch', calls[0]['exits'])
        self.assertEqual(calls[0]['correspondence'], 'disproven')

    def test_row_version_mismatch_is_unproven(self):
        data = model()
        rows, records, base = build()
        rows[1]['source_sha256'] = 'deadbeef'
        calls, _ = correspondence_checks.check_calls(
            data['slices']['script/c1.lua'], rows, records, ENDPOINTS, SHA)
        self.assertIn('C1_row_sha_mismatch', calls[0]['exits'])
        self.assertEqual(calls[0]['correspondence'], 'unproven')

    def test_absent_row_is_unproven_not_disproven(self):
        data = model()
        rows, records, base = build()
        rows = [row for row in rows if row['ptr'] != f'{base}/1/expr']
        calls, _ = correspondence_checks.check_calls(
            data['slices']['script/c1.lua'], rows, records, ENDPOINTS, SHA)
        self.assertIn('C4_row_absent', calls[0]['exits'])
        self.assertEqual(calls[0]['correspondence'], 'unproven')


if __name__ == '__main__':
    unittest.main()
