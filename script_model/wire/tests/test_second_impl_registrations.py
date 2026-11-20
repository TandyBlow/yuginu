# -*- coding: utf-8 -*-
"""注册点切片测试：归属判据、重复计数防御、via 归一、负控制真实性。

固定四件事：
1. `Duel.RegisterEffect(ef,tp)` 的挂载主体是第二个实参（玩家侧），不是 Duel；
2. 注册点落到**最近的前一次创建**上（同作用域同名多次创建时）；
3. 语句自身的调用不进入嵌套函数体（否则同一注册点会被数两遍）；
4. 生产的 `via` 只有三档，粗于源码接收者文本，必须归一后再比，且不掩盖表示缺口。
"""
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[2] / 'docs/wire'
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from second_impl import slice_registrations as sr  # noqa: E402
from slice_stage import registrations_stage as stage  # noqa: E402

SRC = '''function s.initial_effect(c)
\tlocal e1=Effect.CreateEffect(c)
\te1:SetType(EFFECT_TYPE_ACTIVATE)
\tc:RegisterEffect(e1)
\tlocal e2=e1:Clone()
\tc:RegisterEffect(e2)
end
function s.spop(e,tp)
\tlocal c=e:GetHandler()
\tif c:IsRelateToEffect(e) then
\t\tlocal e1=Effect.CreateEffect(c)
\t\tc:RegisterEffect(e1,true)
\tend
end
function s.atkop(e,tp)
\tlocal e1=Effect.CreateEffect(e:GetHandler())
\tDuel.RegisterEffect(e1,tp)
end
function s.trapop(e,tp)
\tlocal e1=Effect.CreateEffect(e:GetHandler())
\tif e1 and e1:RegisterEffect(e1) then
\t\treturn
\tend
end
'''


def _identities():
    from second_impl import slice_effects
    facts = slice_effects.effect_facts(SRC)
    return sr.identities(facts), facts


class RegistrationTests(unittest.TestCase):
    def test_duel_register_target_is_player_argument(self):
        facts = sr.registrations(SRC)
        atk = [f for f in facts if f['scope'] == 'atkop']
        self.assertEqual(atk[0]['via'], 'Duel.RegisterEffect')
        self.assertEqual(atk[0]['target'], 'tp')

    def test_registration_goes_to_nearest_preceding_creation(self):
        identities, facts = _identities()
        labels = [slice_effects_label(f) for f in facts]
        self.assertIn('e1', labels)
        grouped = sr.by_effect(sr.registrations(SRC), identities)
        self.assertEqual(sorted(grouped['e1@spop'][0].keys()),
                         ['line', 'target', 'via'])
        self.assertEqual(len(grouped['e1']), 1)
        self.assertEqual(len(grouped['e2']), 1)

    def test_nested_function_body_is_not_counted_twice(self):
        src = ('function s.a(c)\n'
               '\tlocal f=function()\n'
               '\t\tlocal e1=Effect.CreateEffect(c)\n'
               '\t\tc:RegisterEffect(e1)\n'
               '\tend\n'
               '\treturn f\n'
               'end\n')
        facts = sr.registrations(src)
        self.assertEqual(len(facts), 1)

    def test_registration_in_condition_is_found(self):
        facts = sr.registrations(SRC)
        cond = [f for f in facts if f['scope'] == 'trapop']
        self.assertEqual(len(cond), 1)
        self.assertEqual(cond[0]['effect_var'], 'e1')

    def test_via_normalization_is_coarse_and_documented(self):
        self.assertEqual(stage.normalize_via('c:RegisterEffect'),
                         'c:RegisterEffect')
        self.assertEqual(stage.normalize_via('tc1:RegisterEffect'), 'other')
        self.assertEqual(stage.normalize_via('Duel.RegisterEffect'),
                         'Duel.RegisterEffect')
        self.assertEqual(stage.normalize_via('c:GetEquipTarget():RegisterEffect'),
                         'other')


def slice_effects_label(fact):
    from second_impl import slice_effects
    return slice_effects.node_label(fact)


class CompareTests(unittest.TestCase):
    def doc(self):
        return {'kind': 'card', 'effects': [
            {'node_id': 'e1', 'register': [
                {'via': 'c:RegisterEffect',
                 'target': {'node': 'Name', 'id': 'c'}}]},
            {'node_id': 'e2', 'register': []},
            {'node_id': 'e9', 'register': [
                {'via': 'Duel.RegisterEffect',
                 'target': {'node': 'Lit', 'value': 0}}]},
        ]}

    def test_compare_reports_statuses(self):
        mine = {'e1': [{'via': 'c:RegisterEffect', 'target': 'c'}],
                'e2': [],
                'e9': [{'via': 'Duel.RegisterEffect', 'target': '0'}],
                'e7': [{'via': 'c:RegisterEffect', 'target': 'c'}]}
        rows = {r['effect']: r for r in
                stage.compare_script('script/x.lua', mine, self.doc())}
        self.assertTrue(rows['e1']['agrees'])
        self.assertEqual(rows['e2']['status'], 'empty_both')
        self.assertFalse(rows['e9']['agrees'])
        self.assertEqual(rows['e7']['status'], 'effect_missing_in_production')

    def test_library_scripts_are_marked_not_compared(self):
        mine = {'e1': [{'via': 'c:RegisterEffect', 'target': 'c'}]}
        rows = stage.compare_script('script/utility.lua', mine,
                                    {'kind': 'lib', 'effects': []})
        self.assertEqual(rows[0]['status'], 'library_effects_not_recorded')

    def test_negatives_are_detected(self):
        mine = {'e1': [{'via': 'c:RegisterEffect', 'target': 'c'}]}
        cases = stage.run_negatives('script/x.lua', mine, self.doc())
        self.assertTrue(cases['drop_registration']['detected'])
        self.assertTrue(cases['swap_target']['detected'])
        self.assertTrue(cases['invent_effect']['detected'])


if __name__ == '__main__':
    unittest.main()
