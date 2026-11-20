# -*- coding: utf-8 -*-
"""注册记录的**装配完整性**：合同登记为 engine_assembly 的调用一条都不能漏。

判据来自冻结合同（`primitive_contract.json` 里 kind=engine_assembly 的 14 个方法），
不来自生产侧的装配表，所以「记录漏条」是独立判出来的。只在**同一次绑定**里比：
同名效果变量在不同分支各自装配，不能互相顶替。
"""
import json
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[2] / 'docs/wire'
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import full_pool_content as fpc  # noqa: E402
from slice_stage import records_reg as rr  # noqa: E402

SOURCE = (
    'local s={}\n'
    'function s.f(e,tp)\n'
    '\tlocal c=e:GetHandler()\n'
    '\tlocal e1=Effect.CreateEffect(c)\n'
    '\te1:SetType(EFFECT_TYPE_SINGLE)\n'
    '\te1:SetCode(EFFECT_UPDATE_ATTACK)\n'
    '\te1:SetValue(1000)\n'
    '\te1:SetLabel(7)\n'                    # 不在合同装配表里：不该被要求
    '\tc:RegisterEffect(e1)\n'
    '\tif tp==0 then\n'
    '\t\tlocal e1=Effect.CreateEffect(c)\n'
    '\t\te1:SetType(EFFECT_TYPE_FIELD)\n'
    '\t\tc:RegisterEffect(e1)\n'
    '\tend\n'
    'end\n'
    'return s\n')

CREATION = '/functions/s.f/body/body/1/values/0'


def record(assembly, owner='e1'):
    return {'id': 'script/x.lua#/effects/0#O-REG', 'obligation': 'O-REG',
            'representations': [{'payload': {
                'creation': {'call_ptr': CREATION},
                'assembly': assembly,
                'registration': {
                    'call_ptr': '/functions/s.f/body/body/6/expr',
                    'arg_ptr': '/functions/s.f/body/body/6/expr/args/0'},
                'runtime_context': {'owner': owner}}}],
            'evidence': {'source_ptr': '/effects/0'}}


class AssemblyTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.view = fpc.load_view(SOURCE)
        cls.index = cls.view['index']
        cls.fn = cls.view['functions']['s.f']
        rows = cls.view['statements']
        cls.decl = {}
        for (name, position), statement in rows.items():
            if name != 's.f':
                continue
            call = statement.get('expr') or {}
            method = call.get('method')
            if method in ('SetType', 'SetCode', 'SetValue', 'SetLabel'):
                cls.decl[method] = {
                    'id': 'script/x.lua#/functions/s.f/body/body/%d/expr#O-DECL-ATTR' % position,
                    'obligation': 'O-DECL-ATTR',
                    'representations': [{'payload': {
                        'effect_binding': CREATION}}]}
        cls.by_id = {entry['id']: entry for entry in cls.decl.values()}

    def test_contract_assembly_methods_are_the_frozen_fourteen(self):
        methods = rr.assembly_methods()
        self.assertEqual(len(methods), 14)
        self.assertIn('SetType', methods)
        self.assertNotIn('SetLabel', methods)

    def test_source_assembly_only_counts_the_same_binding(self):
        found = rr.assembly_from_source(self.fn, 'e1', 4)
        self.assertEqual(sorted(found), ['SetCode', 'SetType', 'SetValue'])
        self.assertEqual(len(found['SetType']), 1)     # 分支里那个 e1 不算

    def test_complete_assembly_agrees(self):
        assembly = [self.decl[name]['id']
                    for name in ('SetType', 'SetCode', 'SetValue')]
        row = rr.check_registration('script/x.lua', record(assembly),
                                    self.index, self.by_id)
        self.assertEqual(row['status'], 'agrees')

    def test_missing_assembly_entry_is_detected(self):
        assembly = [self.decl[name]['id'] for name in ('SetType', 'SetCode')]
        row = rr.check_registration('script/x.lua', record(assembly),
                                    self.index, self.by_id)
        self.assertEqual(row['status'], 'assembly_incomplete')
        self.assertEqual(row['assembly_missing_methods'], ['SetValue'])

    def test_extra_assembly_entry_from_other_binding_is_not_enough(self):
        """把分支里那个 e1 的 SetType 拿来凑数：行号不在同一绑定内，仍算缺。"""
        inner_ptr = ('/functions/s.f/body/body/7/branches/0/body/body/1/expr')
        inner_id = f'script/x.lua#{inner_ptr}#O-DECL-ATTR'
        extra = dict(self.by_id[self.decl['SetType']['id']], id=inner_id)
        extra['representations'][0]['payload']['effect_binding'] = CREATION
        by_id = dict(self.by_id)
        by_id[inner_id] = extra
        assembly = [self.decl[name]['id'] for name in ('SetCode', 'SetValue')]
        assembly.append(inner_id)
        row = rr.check_registration('script/x.lua', record(assembly),
                                    self.index, by_id)
        self.assertEqual(row['status'], 'assembly_incomplete')
        self.assertEqual(row['assembly_missing_methods'], ['SetType'])


if __name__ == '__main__':
    unittest.main()
