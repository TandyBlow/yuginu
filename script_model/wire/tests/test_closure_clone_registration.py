# -*- coding: utf-8 -*-
"""克隆效果的注册记录：`local e2=e1:Clone()` 也是创建点。

实测缺口（修前）：全池 2,449 个脚本、3,175 个 `Clone` 创建点，其中只有 2 个
在交付里有 `O-REG` 记录。原因在两个入口都只认 `callee.name == 'CreateEffect'`：

- `/effects/N` 入口：`closure_lifecycle._fn_of_creation` 只拿方法名
  `CreateEffect` 的行比对，克隆的创建节点是 `Invoke e1:Clone()`，永远比不中，
  于是函数名解不出，后续创建点查询拿 `fn=None` 返回空；
- `RegisterEffect` 语句入口：`_effect_var` 取到 `e2` 后查创建点，同样只认
  `CreateEffect`，返回空 → 记录被丢弃。

`script/c10000.lua` 的 `spop` 里就是这种写法（e1 创建 → e1 注册 → e2=e1:Clone()
→ e2:SetCode → e2 注册），可以直接当作真实卡样本。
"""
import unittest

from .. import closure_lifecycle, closure_pool, closure_run, closure_v2

CASE = 'script/c10000.lua'
CLONE_STMT = 8        # local e2=e1:Clone()
CLONE_REGISTER = 10   # c:RegisterEffect(e2)
CLONE_SETCODE = 9     # e2:SetCode(EFFECT_SET_DEFENSE)


class CloneRegistrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows = None
        for path, group in closure_pool._ledger_groups({CASE}):
            rows = group
        cls.index = {(row['path'], row['ptr']): row for row in rows}
        cls.rows = rows
        rules, versions = closure_pool.setup()
        cls.records = {}
        for row, inst in closure_pool._open_instances(rows):
            if inst['obligation'] == 'O-FIDELITY':
                continue
            for record in closure_run._dispatch(row, rules, cls.index,
                                                versions):
                cls.records[record['id']] = record

    def test_clone_effect_has_registration_record(self):
        # 克隆效果的注册记录键在效果对象上（`/effects/N`）；冻结总账里
        # `e2=e1:Clone()` 那一行本身没有 O-REG 实例，注册语句行也没有，
        # 所以效果对象这一条是它唯一的注册记录，不能丢。
        payload = self.records[f'{CASE}#/effects/3#O-REG'][
            'representations'][0]['payload']
        self.assertEqual(payload['registration']['call_ptr'],
                         f'/functions/c10000.spop/body/body/'
                         f'{CLONE_REGISTER}/expr')

    def test_clone_record_points_at_the_clone_line(self):
        creation = f'/functions/c10000.spop/body/body/{CLONE_STMT}/values/0'
        payload = self.records[f'{CASE}#/effects/3#O-REG'][
            'representations'][0]['payload']
        self.assertEqual(payload['creation']['call_ptr'], creation)

    def test_cloned_effect_attributes_are_listed_as_assembly(self):
        creation = f'/functions/c10000.spop/body/body/{CLONE_STMT}/values/0'
        payload = self.records[f'{CASE}#/effects/3#O-REG'][
            'representations'][0]['payload']
        self.assertIn(f'{CASE}#/functions/c10000.spop/body/body/'
                      f'{CLONE_SETCODE}/expr#O-DECL-ATTR', payload['assembly'])
        self.assertEqual(payload['runtime_context']['owner'], 'e2')

    def test_original_effect_record_is_unchanged(self):
        creation = '/functions/c10000.spop/body/body/2/values/0'
        payload = self.records[f'{CASE}#{creation}#O-REG'][
            'representations'][0]['payload']
        self.assertEqual(payload['registration']['call_ptr'],
                         '/functions/c10000.spop/body/body/7/expr')

    def test_non_creation_value_still_refused(self):
        # `e2=e1` 这种不是创建；`is_creation` 必须拒绝
        self.assertFalse(closure_v2.is_creation(
            {'node': 'Name', 'id': 'e1'}))
        self.assertFalse(closure_v2.is_creation(
            {'node': 'Call', 'callee': {'name': 'Other'}, 'args': []}))
        self.assertTrue(closure_v2.is_creation(
            {'node': 'Call', 'callee': {'name': 'CreateEffect'}, 'args': []}))
        self.assertTrue(closure_v2.is_creation(
            {'node': 'Invoke', 'method': 'Clone', 'args': []}))


if __name__ == '__main__':
    unittest.main()
