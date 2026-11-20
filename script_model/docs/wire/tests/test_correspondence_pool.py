# -*- coding: utf-8 -*-
"""全池对应判据的形状/行号规则：源码侧预期与账本行字段的组合。"""
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import correspondence_pool as pool  # noqa: E402


def call(shape, method='m', receiver='e', kind='name', stmt_line=10):
    return {'shape': shape, 'method': method, 'receiver': receiver,
            'receiver_kind': kind, 'stmt_line': stmt_line}


def row(span=10, form='field', method='m', receiver='e'):
    return {'span': span, 'callee': {'form': form, 'method': method,
                                     'receiver_lexical': receiver}}


class MatchTests(unittest.TestCase):

    def test_name_receiver_requires_field_form_and_name(self):
        self.assertTrue(pool._matches(call('invoke'), row()))
        self.assertFalse(pool._matches(call('invoke'), row(form='other')))
        self.assertFalse(pool._matches(call('invoke'), row(receiver='x')))

    def test_chained_receiver_checks_method_only(self):
        value = call('invoke', receiver='f()', kind='call')
        self.assertTrue(pool._matches(value, row(form='chained_call',
                                               receiver=None)))
        self.assertFalse(pool._matches(value, row(form='chained_call',
                                                  receiver=None, method='n')))

    def test_call_of_call_and_index_call_forms(self):
        self.assertTrue(pool._matches(call('call_of_call', receiver=None,
                                           kind=None),
                                      row(form='chained_call', method=None,
                                          receiver=None)))
        self.assertFalse(pool._matches(call('call_of_call', receiver=None,
                                            kind=None),
                                       row(form='field', method=None,
                                           receiver=None)))
        self.assertTrue(pool._matches(call('index_call', receiver='t[k]',
                                           kind='index'),
                                      row(form='dynindex', method=None,
                                          receiver='t[k]')))

    def test_span_mismatch_always_fails(self):
        self.assertFalse(pool._matches(call('invoke'), row(span=11)))


if __name__ == '__main__':
    unittest.main()
