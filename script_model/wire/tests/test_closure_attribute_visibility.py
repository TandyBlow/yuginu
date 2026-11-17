# -*- coding: utf-8 -*-
"""属性行（SetType/SetCode…）只能挂到**词法可见**的创建点上。

审计要求「生产侧同样要查同类弱点」：`closure_declarations._binding_spans` 原来只按
行号取最近的 `var ← Effect.CreateEffect(...)`，于是一个分支里的创建会被另一个分支
里的 `var:SetCode(...)` 借走。指针的层级本身就是 Lua 的词法块嵌套，用它判断可见性
比行号可靠，也不需要数据流分析。
"""
import pathlib
import sys
import unittest

WIRE = pathlib.Path(__file__).resolve().parents[2] / 'wire'
if str(WIRE.parent) not in sys.path:
    sys.path.insert(0, str(WIRE.parent))
if str(WIRE) not in sys.path:
    sys.path.insert(0, str(WIRE))

from wire import closure_declarations as decl  # noqa: E402
from wire import closure_scope as cs  # noqa: E402


class VisibilityTests(unittest.TestCase):

    def test_same_block_is_visible(self):
        self.assertTrue(cs.visible_at('/functions/f/body/body/1/values/0',
                                      '/functions/f/body/body/3/expr'))

    def test_nested_block_sees_outer_binding(self):
        self.assertTrue(cs.visible_at(
            '/functions/f/body/body/1/values/0',
            '/functions/f/body/body/3/branches/0/body/body/2/expr'))

    def test_sibling_branch_is_not_visible(self):
        self.assertFalse(cs.visible_at(
            '/functions/f/body/body/3/branches/1/body/body/0/values/0',
            '/functions/f/body/body/3/branches/0/body/body/2/expr'))

    def test_inner_binding_not_visible_outside(self):
        self.assertFalse(cs.visible_at(
            '/functions/f/body/body/3/branches/0/body/body/0/values/0',
            '/functions/f/body/body/9/expr'))

    def test_block_prefix_strips_field_and_statement(self):
        self.assertEqual(cs.block_prefix('/functions/f/body/body/1/values/0'),
                         '/functions/f/body/body')
        self.assertEqual(
            cs.block_prefix('/functions/f/body/body/3/branches/0/body/body/2/expr/args/1'),
            '/functions/f/body/body/3/branches/0/body/body')



class SameBindingTests(unittest.TestCase):
    """`_same_binding` 必须在**各自使用点**上算最近且可见的创建点。

    反例（`script/c29265962.lua` 实录形态）：

    ```lua
    if cond then
        while ec do
            local e1=Effect.CreateEffect(...)   -- 行 45（循环体内）
            e1:SetType(EFFECT_TYPE_SINGLE)      -- 行 46
            ec:RegisterEffect(e1)
            ec=g:GetNext()
        end
        local e1=Effect.CreateEffect(...)       -- 行 56
        e1:SetType(EFFECT_TYPE_SINGLE)          -- 行 57
        e1:SetCode(EFFECT_CANNOT_ATTACK)        -- 行 58
    end
    if cond2 then
        local e1=Effect.CreateEffect(...)       -- 行 71（另一个分支）
        e1:SetType(EFFECT_EQUIP_LIMIT)          -- 行 72
    end
    ```

    只按行号取「最近的创建」会让行 58 的 SetCode 认领行 72 的 SetType——那是另一个
    分支里的另一个对象。把不可见的创建从候选里删掉也不行：最近值会塌到同一个上。
    正确做法是在每个使用点各自取「最近且可见」的创建点，再比较是不是同一条。
    """
    row = {'ptr': '/functions/f/body/body/3/branches/0/body/body/8/expr',
           'span': 58}
    same = {'ptr': '/functions/f/body/body/3/branches/0/body/body/7/expr',
            'span': 57}
    inner = {'ptr': '/functions/f/body/body/3/branches/0/body/body/4/body/body/2/expr',
             'span': 46}
    other_branch = {'ptr': '/functions/f/body/body/5/branches/0/body/body/1/expr',
                    'span': 72}
    spans = [(45, '/functions/f/body/body/3/branches/0/body/body/4/body/body/0/values/0'),
             (56, '/functions/f/body/body/3/branches/0/body/body/6/values/0'),
             (71, '/functions/f/body/body/5/branches/0/body/body/0/values/0')]

    def test_same_branch_matches(self):
        self.assertTrue(decl._same_binding(self.row, self.same, self.spans))

    def test_loop_inner_binding_does_not_match(self):
        self.assertFalse(decl._same_binding(self.row, self.inner, self.spans))

    def test_sibling_branch_does_not_match(self):
        self.assertFalse(decl._same_binding(self.row, self.other_branch,
                                            self.spans))


if __name__ == '__main__':
    unittest.main()
