# -*- coding: utf-8 -*-
"""Q-§7 库返回创建点的独立复核：正例通过，错引用拒绝。"""
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import records_reg  # noqa: E402

PATH = 'script/c12157563.lua'
CALL = '/functions/s.initial_effect/body/body/0/values/0'
LIB = ('script/procedure.lua#/functions/Auxiliary.'
       'AddRitualProcUltimate/body/body/1/values/0')


class LibraryCreationTests(unittest.TestCase):

    def test_known_helper_is_proven(self):
        ok, detail = records_reg._library_creation_ok(PATH, CALL, LIB)
        self.assertTrue(ok, detail)

    def test_wrong_library_reference_is_rejected(self):
        ok, detail = records_reg._library_creation_ok(
            PATH, CALL, LIB.replace('procedure.lua', 'utility.lua'))
        self.assertFalse(ok)
        self.assertIn(detail, ('lib_creation_not_proven',
                               'lib_return_mismatch'))

    def test_missing_reference_is_rejected(self):
        ok, detail = records_reg._library_creation_ok(PATH, CALL, None)
        self.assertFalse(ok)
        self.assertEqual(detail, 'lib_ref_missing')


if __name__ == '__main__':
    unittest.main()
