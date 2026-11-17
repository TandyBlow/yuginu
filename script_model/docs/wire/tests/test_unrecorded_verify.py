# -*- coding: utf-8 -*-
"""未记录位点分类：账本欠/不在账本/记录存在。"""
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import unrecorded_positions_verify as verify  # noqa: E402


class ClassifyTests(unittest.TestCase):

    def test_duration(self):
        self.assertEqual(verify.classify('O-DURATION', {'O-DURATION': 'gap'},
                                         False), 'owed_missing')
        self.assertEqual(verify.classify('O-DURATION', {}, False),
                         'obligation_absent')
        self.assertEqual(verify.classify('O-DURATION', {'O-DURATION': 'gap'},
                                         True), 'record_present')

    def test_scope_families(self):
        self.assertEqual(verify.classify('O-IDENT', {}, False),
                         'not_in_ledger')
        self.assertEqual(verify.classify('O-REG', {'O-REG': 'gap'}, False),
                         'owed_missing')


if __name__ == '__main__':
    unittest.main()
