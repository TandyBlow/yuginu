# -*- coding: utf-8 -*-
"""SetCode 归因：组合类型、绑定、克隆三类判定。"""
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[2] / 'docs/wire'
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import full_pool_content as fpc  # noqa: E402
from slice_stage import setcode_attribution as sa  # noqa: E402

SRC = '''function s.f(c,e,tp)
\tlocal e1=Effect.CreateEffect(c)
\te1:SetType(EFFECT_TYPE_FIELD+EFFECT_TYPE_TRIGGER_F)
\te1:SetCode(EVENT_SUMMON_SUCCESS)
\tlocal e2=e1:Clone()
\te2:SetCode(EVENT_TO_GRAVE)
\tlocal e3=Effect.CreateEffect(c)
\te3:SetType(EFFECT_TYPE_SINGLE)
\te3:SetCode(EFFECT_CANNOT_ATTACK)
end
'''

PAIRS = {('EFFECT_TYPE_SINGLE', 'EFFECT_CANNOT_ATTACK'),
         ('EFFECT_TYPE_FIELD', 'EVENT_SUMMON_SUCCESS')}
CODES = {'EVENT_SUMMON_SUCCESS', 'EVENT_TO_GRAVE', 'EFFECT_CANNOT_ATTACK'}


class ClassificationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.view = fpc.load_view(SRC)

    def cases(self):
        return sa.classify_script('script/x.lua', [], self.view, PAIRS, CODES)

    def test_composite_type_is_reported_separately(self):
        rows = [row for row in self.cases()
                if row['code'] == 'EVENT_SUMMON_SUCCESS']
        self.assertEqual(rows[0]['reason'], 'composite_type_not_in_roster')
        self.assertIn('+', rows[0]['type'])

    def test_clone_has_no_type_in_its_binding(self):
        rows = [row for row in self.cases() if row['code'] == 'EVENT_TO_GRAVE']
        self.assertEqual(rows[0]['reason'], 'no_settype_in_binding')
        self.assertIsNone(rows[0]['type'])

    def test_pair_in_roster_but_unrecorded_is_flagged(self):
        rows = [row for row in self.cases()
                if row['code'] == 'EFFECT_CANNOT_ATTACK']
        self.assertEqual(rows[0]['reason'], 'pair_present_but_unrecorded')

    def test_recorded_site_is_skipped(self):
        record = {'obligation': 'O-TRIGGER',
                  'evidence': {'source_ptr':
                               '/functions/s.f/body/body/7/expr'}}
        rows = sa.classify_script('script/x.lua', [record], self.view,
                                  PAIRS, CODES)
        self.assertNotIn('EFFECT_CANNOT_ATTACK', {row['code'] for row in rows})


if __name__ == '__main__':
    unittest.main()
