# -*- coding: utf-8 -*-
"""触发码记录测试：跨语句收集 SetType、同名遮蔽时的绑定选择、未判与差异。"""
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[2] / 'docs/wire'
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import full_pool_content as fpc  # noqa: E402
from slice_stage import records_trigger as rt  # noqa: E402

SRC = '''function s.initial_effect(c)
\tlocal e1=Effect.CreateEffect(c)
\te1:SetType(EFFECT_TYPE_SINGLE)
\te1:SetCode(EFFECT_CANNOT_ATTACK)
\tc:RegisterEffect(e1)
\tif Duel.GetTurnCount()>10 then
\t\tlocal e2=Effect.CreateEffect(c)
\t\te2:SetType(EFFECT_TYPE_IGNITION)
\t\te2:SetCode(EFFECT_UPDATE_ATTACK)
\t\tc:RegisterEffect(e2)
\tend
end
function s.spop(e,tp,eg,ep,ev,re,r,rp)
\tif Duel.SSet(tp,c)~=0 then
\t\tlocal e1=Effect.CreateEffect(e:GetHandler())
\t\te1:SetType(EFFECT_TYPE_SINGLE)
\t\te1:SetCode(EFFECT_CANNOT_ATTACK)
\tend
\tif Duel.GetTurnCount()>5 then
\t\tlocal e1=Effect.CreateEffect(e:GetHandler())
\t\te1:SetCode(EFFECT_CANNOT_ATTACK)
\tend
end
'''


def record(ptr, code, effect_type=None):
    payload = {'code': code}
    if effect_type:
        payload['effect_type'] = effect_type
    return {'id': 't' + ptr, 'obligation': 'O-TRIGGER',
            'evidence': {'source_ptr': ptr},
            'representations': [{'payload': payload}]}


class TriggerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = fpc.load_view(SRC)['index']

    def check(self, ptr, code, effect_type=None):
        return rt.check_trigger('p', record(ptr, code, effect_type),
                                self.index)

    def test_effect_type_collected_across_statements(self):
        row = self.check('/functions/s.initial_effect/body/body/2/expr',
                         'EFFECT_CANNOT_ATTACK', 'EFFECT_TYPE_SINGLE')
        self.assertEqual(row['status'], 'agrees')
        self.assertEqual(row['binding_basis'], 'unique')

    def test_shadowed_binding_uses_nearest_preceding(self):
        row = self.check('/functions/s.spop/body/body/0/branches/0/'
                         'body/body/2/expr',
                         'EFFECT_CANNOT_ATTACK', 'EFFECT_TYPE_SINGLE')
        self.assertEqual(row['status'], 'agrees')
        self.assertEqual(row['binding_basis'], 'nearest_preceding')
        self.assertGreater(row['binding_line'], 0)

    def test_missing_set_type_is_unjudged(self):
        row = self.check('/functions/s.spop/body/body/1/branches/0/'
                         'body/body/1/expr',
                         'EFFECT_CANNOT_ATTACK', 'EFFECT_TYPE_SINGLE')
        # 第二个分支里没有 SetType：收集为空，如实未判而不是判「不符」
        self.assertEqual(row['status'], 'effect_type_unchecked')
        self.assertEqual(row['reason'], 'no_set_type_between_binding_and_target')

    def test_set_type_after_set_code_is_collected(self):
        source = ('function s.f(c)\n'
                  ' local e1=Effect.CreateEffect(c)\n'
                  ' e1:SetCode(EFFECT_CHANGE_TYPE)\n'
                  ' e1:SetType(EFFECT_TYPE_SINGLE)\n'
                  ' c:RegisterEffect(e1)\n'
                  'end\n')
        row = rt.check_trigger(
            'p', record('/functions/s.f/body/body/1/expr',
                        'EFFECT_CHANGE_TYPE', 'EFFECT_TYPE_SINGLE'),
            fpc.load_view(source)['index'])
        self.assertEqual(row['status'], 'agrees')

    def test_wrong_effect_type_differs(self):
        row = self.check('/functions/s.initial_effect/body/body/2/expr',
                         'EFFECT_CANNOT_ATTACK', 'EFFECT_TYPE_QUICK_O')
        self.assertEqual(row['status'], 'effect_type_differs')

    def test_wrong_code_differs(self):
        row = self.check('/functions/s.initial_effect/body/body/2/expr',
                         'EFFECT_INVENTED')
        self.assertEqual(row['status'], 'code_differs')


if __name__ == '__main__':
    unittest.main()
