# -*- coding: utf-8 -*-
"""源码位点枚举口径：SetValue 按载荷种类分开，O-DEP 只认调用语句。"""
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[2] / 'docs/wire'
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import full_pool_content as fpc  # noqa: E402
from slice_stage import source_obligations as so  # noqa: E402

SRC = '''function s.f(c,e,tp)
\tlocal a=Duel.GetMatchingGroup(nil,tp,LOCATION_DECK,0,nil)
\tlocal e1=Effect.CreateEffect(c)
\te1:SetType(EFFECT_TYPE_SINGLE)
\te1:SetValue(1000)
\te1:SetValue(s.f)
\tDuel.SendtoGrave(a,REASON_EFFECT)
end
'''


class EnumerationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.view = fpc.load_view(SRC)
        cls.sites = so.enumerate_sites(cls.view)

    def test_literal_setvalue_is_not_an_operation_site(self):
        # 语句下标 3 是 SetValue(1000)：字面量载荷属 O-DECL-ATTR
        self.assertNotIn(('s.f', 3), self.sites['O-OPERATION'])

    def test_reference_setvalue_is_an_operation_site(self):
        self.assertIn(('s.f', 4), self.sites['O-OPERATION'])

    def test_setoperation_is_an_operation_site(self):
        source = SRC.replace('\te1:SetValue(s.f)', '\te1:SetOperation(s.f)')
        sites = so.enumerate_sites(fpc.load_view(source))
        self.assertIn(('s.f', 4), sites['O-OPERATION'])

    def test_creation_and_calls_are_separate_families(self):
        self.assertIn(('s.f', 1), self.sites['O-IDENT'])
        self.assertIn(('s.f', 1), self.sites['O-DEP'])
        self.assertIn(('s.f', 3), self.sites['O-DEP'])
        self.assertNotIn(('s.f', 0), self.sites['O-OPERATION'])

    def test_setcode_site_is_trigger(self):
        source = SRC.replace('\te1:SetValue(s.f)', '\te1:SetCode(EFFECT_UPDATE_ATTACK)')
        sites = so.enumerate_sites(fpc.load_view(source))
        self.assertIn(('s.f', 4), sites['O-TRIGGER'])


if __name__ == '__main__':
    unittest.main()
