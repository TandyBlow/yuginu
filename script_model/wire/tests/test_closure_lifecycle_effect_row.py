# -*- coding: utf-8 -*-
"""`/effects/N` 行（EffectRecord）：创建点由总账指明，身份仍要在源码里证明。

两个真实缺陷（`script/c10032958.lua`）：

1. 创建在 `if/elseif/else` 分支里时，`_record` 走的是「函数级唯一创建点」解析，
   分支里的创建点找不到 → 记录直接不产生（该卡 4 个效果只出 1 个）；
2. 总账用 `e1#2` / `e1#3` 区分同名效果变量，名字后缀没去掉 → 装配行一条都匹配不上。

两者都不涉及新判据：创建点仍要 `proven_creation` 证明是效果对象，装配与注册仍要求
与创建点同一次绑定。修后 `c10032958` 的 4 个效果各有 O-REG，且创建点分别落在
三个不同分支与 `initial_effect`。
"""
import pathlib
import sys
import unittest

WIRE = pathlib.Path(__file__).resolve().parents[2] / 'wire'
if str(WIRE.parent) not in sys.path:
    sys.path.insert(0, str(WIRE.parent))
if str(WIRE) not in sys.path:
    sys.path.insert(0, str(WIRE))

from wire import closure_lifecycle as cl  # noqa: E402
from wire import closure_pool, closure_v2  # noqa: E402

PATH = 'script/c10032958.lua'


def _index():
    for path, rows in closure_pool._ledger_groups():
        if path == PATH:
            return {(row['path'], row['ptr']): row for row in rows}
    raise AssertionError(f'{PATH} not in ledger')


class EffectRowTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.index = _index()
        cls.rules, cls.versions = closure_pool.setup()

    def _record(self, ptr):
        return cl.build(self.index[(PATH, ptr)], self.index, self.versions)

    def test_each_effect_row_produces_a_record(self):
        for name in ('/effects/0', '/effects/1', '/effects/2', '/effects/3'):
            with self.subTest(effect=name):
                self.assertIsNotNone(self._record(name))

    def test_creation_pointer_is_the_branch_local_creation(self):
        payload = self._record('/effects/2')['representations'][0]['payload']
        self.assertEqual(
            payload['creation']['call_ptr'],
            '/functions/c10032958.reg/body/body/0/branches/1/body/body/0/values/0')
        self.assertEqual(payload['registration']['call_ptr'],
                         '/functions/c10032958.reg/body/body/0/branches/1/body/body/7/expr')

    def test_named_suffix_is_stripped_from_the_variable(self):
        payload = self._record('/effects/3')['representations'][0]['payload']
        self.assertEqual(payload['runtime_context']['owner'], 'e1')
        self.assertTrue(payload['assembly'])

    def test_unproven_creation_yields_no_record(self):
        """总账指明的创建点证不出是效果对象时，不产记录（不猜）。"""
        row = dict(self.index[(PATH, '/effects/0')])
        row['source_candidates'] = ['/functions/c10032958.initial_effect/body/body/0']
        self.assertIsNone(cl.build(row, self.index, self.versions))


if __name__ == '__main__':
    unittest.main()
