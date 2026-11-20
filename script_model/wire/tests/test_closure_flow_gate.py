# -*- coding: utf-8 -*-
"""生产侧同样的流/作用域闸门：嵌套块里的赋值不能当成没发生。

`local e=Effect.CreateEffect(); if f then e=Group.CreateGroup() end; local h=e:Clone()`
这类写法里，同块最近赋值不足以证明身份；`closure_scope._resolve` 必须放弃认领，
让记录消失（缺口）而不是拼一条假身份。
"""
import pathlib
import sys
import unittest

WIRE = pathlib.Path(__file__).resolve().parents[2] / 'wire'
if str(WIRE.parent) not in sys.path:
    sys.path.insert(0, str(WIRE.parent))
if str(WIRE) not in sys.path:
    sys.path.insert(0, str(WIRE))

from wire import closure_scope as cs  # noqa: E402

CREATION = {'node': 'Call', 'callee': {'node': 'Field', 'obj': {'node': 'Name', 'id': 'Effect'},
                                       'name': 'CreateEffect'}, 'args': []}
GROUP = {'node': 'Call', 'callee': {'node': 'Field', 'obj': {'node': 'Name', 'id': 'Group'},
                                    'name': 'CreateGroup'}, 'args': []}
CLONE = {'node': 'Invoke', 'obj': {'node': 'Name', 'id': 'e'}, 'method': 'Clone', 'args': []}


def local(name, value):
    return {'node': 'LocalAssign', 'targets': [{'id': name}], 'values': [value]}


def assign(name, value):
    return {'node': 'Assign', 'targets': [{'id': name}], 'values': [value]}


def if_block(body):
    return {'node': 'If', 'branches': [{'cond': {}, 'body': {'body': body}}]}


class FlowGateTests(unittest.TestCase):

    def test_nested_reassignment_invalidates(self):
        stmts = [local('e', CREATION), if_block([assign('e', GROUP)]),
                 local('h', CLONE)]
        hit = cs._resolve(stmts, '/functions/f/body/body', ['2', 'values', '0'], 'e')
        self.assertIsNone(hit)

    def test_nested_local_is_not_visible(self):
        stmts = [if_block([local('e', CREATION)]), local('h', CLONE)]
        hit = cs._resolve(stmts, '/functions/f/body/body', ['1', 'values', '0'], 'e')
        self.assertIsNone(hit)

    def test_straight_line_binding_still_resolves(self):
        stmts = [local('e', CREATION), local('h', CLONE)]
        hit = cs._resolve(stmts, '/functions/f/body/body', ['1', 'values', '0'], 'e')
        self.assertIsNotNone(hit)
        self.assertEqual(hit[1], '/functions/f/body/body/0')

    def test_straight_line_reassignment_resolves(self):
        stmts = [local('e', GROUP), assign('e', CREATION), local('h', CLONE)]
        hit = cs._resolve(stmts, '/functions/f/body/body', ['2', 'values', '0'], 'e')
        self.assertIsNotNone(hit)
        self.assertEqual(hit[1], '/functions/f/body/body/1')

    def test_write_inside_use_condition_body_does_not_invalidate(self):
        """`if g:GetCount()>0 then g=g:Select(...) end` 的条件求值时分支体未执行。"""
        stmts = [local('g', GROUP), if_block([assign('g', GROUP)]), local('h', CLONE)]
        hit = cs._resolve(stmts, '/functions/f/body/body', ['1', 'branches', '0',
                                                           'cond', 'lhs'], 'g')
        self.assertIsNotNone(hit)
        self.assertEqual(hit[1], '/functions/f/body/body/0')

    def test_reassignment_after_use_keeps_binding(self):
        stmts = [local('e', CREATION), local('h', CLONE), assign('e', GROUP)]
        hit = cs._resolve(stmts, '/functions/f/body/body', ['1', 'values', '0'], 'e')
        self.assertIsNotNone(hit)
        self.assertEqual(hit[1], '/functions/f/body/body/0')


if __name__ == '__main__':
    unittest.main()
