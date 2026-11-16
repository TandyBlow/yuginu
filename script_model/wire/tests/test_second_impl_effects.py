# -*- coding: utf-8 -*-
"""效果事实切片的独立测试：来源判定、编号、属性归属、递归工厂与环引用防御。

这些测试固定的是**判定口径**，不是生产的答案：期望值全部从源码读出来写死，
失败说明独立实现与本文件描述的口径不一致。
"""
import pathlib
import sys
import unittest
import zipfile

DOCS = pathlib.Path(__file__).resolve().parents[2] / 'docs/wire'
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from second_impl import slice_effects, slice_effects_helper, source_cache  # noqa: E402

ZIP = pathlib.Path('D:/software/MDPro3/Data/script.zip')


class EffectFactTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.archive = zipfile.ZipFile(str(ZIP))

    @classmethod
    def loader(cls, path):
        return cls.archive.read(path).decode('utf-8')

    def facts(self, path):
        index = source_cache.SourceIndex(self.loader)
        return slice_effects.effect_facts(self.loader(path), path,
                                          self.loader, index)

    def test_wrapper_factory_chain_is_followed(self):
        """`AddRitualProcGreater2` 转调 `AddRitualProcUltimate`，要跟到效果创建。"""
        facts = {f['effect_var']: f for f in self.facts('script/c25726386.lua')}
        self.assertEqual(facts['e1']['origin'], 'helper_created')
        self.assertEqual(facts['e2']['origin'], 'create')

    def test_group_clone_is_not_an_effect(self):
        """`local sg=sg1:Clone()` 是组的克隆，不能算效果对象。"""
        vars_ = {f['effect_var'] for f in self.facts('script/c1498449.lua')}
        self.assertNotIn('sg', vars_)
        self.assertEqual(vars_, {'e1', 'e2'})

    def test_repeated_creation_gets_ordinal(self):
        """同作用域同名两次创建：第 2 次序号为 2（与生产 `e2#2` 同口径）。"""
        facts = self.facts('script/c50263751.lua')
        e2 = [(f['effect_var'], f['ordinal'], f['origin']) for f in facts
              if f['effect_var'] == 'e2']
        self.assertEqual(sorted(e2), [('e2', 1, 'clone'), ('e2', 2, 'create')])

    def test_attrs_belong_to_preceding_creation(self):
        """`e2` 的两次创建各自只拿自己后面的 Set* 属性。"""
        facts = [f for f in self.facts('script/c50263751.lua')
                 if f['effect_var'] == 'e2']
        first, second = sorted(facts, key=lambda f: f['ordinal'])
        self.assertEqual([a['set'] for a in first['attrs']], ['SetCode'])
        self.assertEqual([a['set'] for a in second['attrs']],
                         ['SetType', 'SetCode', 'SetCondition', 'SetOperation'])

    def test_mutually_recursive_wrappers_terminate(self):
        """互相转调的包装函数不能无限下钻，且不产生错误结论。"""
        src = ('function A.x() return A.y() end\n'
               'function A.y() return A.x() end\n'
               'function A.initial_effect(c)\n'
               '\tlocal e1=A.x(c)\n'
               '\te1:SetType(EFFECT_TYPE_ACTIVATE)\n'
               '\tc:RegisterEffect(e1)\n'
               'end\n')
        texts = {'script/fake.lua': src, 'script/utility.lua': '',
                 'script/procedure.lua': ''}
        index = source_cache.SourceIndex(lambda p: texts[p])
        verdict = slice_effects_helper.returns_effect(
            'script/fake.lua', {'kind': 'call',
                                'callee': {'kind': 'field',
                                           'obj': {'kind': 'name',
                                                   'name': 'A'},
                                           'name': 'x'}},
            lambda p: texts[p], {}, index)
        self.assertIs(verdict, False)

    def test_unresolvable_helper_is_not_guessed(self):
        """找不到定义 → None（不猜），而不是 False。"""
        src = ('function s.initial_effect(c)\n'
               '\tlocal e1=Duel.SomeUnknownFactory(c)\n'
               '\te1:SetType(EFFECT_TYPE_ACTIVATE)\n'
               '\tc:RegisterEffect(e1)\n'
               'end\n')
        texts = {'script/fake.lua': src, 'script/utility.lua': '',
                 'script/procedure.lua': ''}
        index = source_cache.SourceIndex(lambda p: texts[p])
        verdict = slice_effects_helper.returns_effect(
            'script/fake.lua', {'kind': 'call',
                                'callee': {'kind': 'field',
                                           'obj': {'kind': 'name',
                                                   'name': 'Duel'},
                                           'name': 'SomeUnknownFactory'}},
            lambda p: texts[p], {}, index)
        self.assertIsNone(verdict)


if __name__ == '__main__':
    unittest.main()
