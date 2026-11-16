# -*- coding: utf-8 -*-
"""克隆接收者身份：`Clone` 只是方法名，不是效果对象的证据。

审计抓到的假阳性（修前）：独立实现把

```lua
local g=Group.CreateGroup()
local h=g:Clone()
h:GetCount()
```

里 `recv_kind=Effect` 的记录判成 `agrees`——理由仅仅是右值是 `:Clone()`。
同一个漏洞在生产侧也有：`Unrelated.CreateEffect()` 被当成效果创建。两边共用
「方法名 = 身份」这条启发式，独立性因此不成立。

修法：两侧各自从源码绑定证明接收者是效果对象。`Effect.CreateEffect` 要求
接收者是未遮蔽的 `Effect` 命名空间；`x:Clone()` / `Effect.Clone(x)` 要求 `x`
的最近局部绑定本身能证明。证不出就记未判，不得认领。
"""
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[2] / 'docs/wire'
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import records_attr as ra  # noqa: E402
from script_model.wire import closure_scope as cs  # noqa: E402


def ident(ptr, chain, recv='Effect'):
    return {'id': 'i', 'obligation': 'O-IDENT',
            'evidence': {'source_ptr': ptr},
            'representations': [{'payload': {
                'chain': chain, 'recv_kind': recv, 'rule_id': 'IR-LOCAL-CREATE'}}]}


def chain_for(creation_index, use_index):
    """生产侧的链形状：`[创建语句的 values/0, 使用点语句/expr]`。"""
    return [f'/functions/s.f/body/body/{creation_index}/values/0',
            f'/functions/s.f/body/body/{use_index}/expr']


class GroupCloneTests(unittest.TestCase):
    """Group 的 Clone 不能被当成效果对象的创建。"""

    src = ('local s={}\n'
           'function s.f()\n'
           '\tlocal g=Group.CreateGroup()\n'
           '\tlocal h=g:Clone()\n'
           '\th:GetCount()\n'
           'end\n'
           'return s\n')

    @classmethod
    def setUpClass(cls):
        cls.stmts = ra._statements(cls.src)
        cls.tops = ra.records_repr.mine_top_statements(cls.src)
        cls.fns = ra._functions(cls.src)
        cls.ptr = '/functions/s.f/body/body/2/expr'

    def _check(self):
        record = ident(self.ptr, chain_for(1, 2))
        return ra.check_ident('script/audit.lua', record, self.stmts,
                              self.tops, self.fns)

    def test_group_clone_is_not_accepted_as_effect(self):
        row = self._check()
        self.assertNotEqual(row['status'], 'agrees')
        self.assertEqual(row['status'], 'recv_kind_differs')
        self.assertEqual(row['reason'], 'creation_receiver_not_effect')

    def test_group_clone_record_is_reported_as_different(self):
        # 声称 Effect、源码是 Group → 必须是 differs，不能是 agrees，也不能是未判
        row = self._check()
        self.assertIn(row['status'], ('recv_kind_differs',))

    def test_production_gate_rejects_group_clone(self):
        # 生产侧同一份源码：`h` 的创建点证明不出来
        self.assertFalse(cs.proven_creation(
            'script/audit.lua', '/functions/s.f/body/body/2',
            {'node': 'Invoke', 'obj': {'node': 'Name', 'id': 'g'},
             'method': 'Clone', 'args': []}, 'h'))


class UnrelatedFactoryTests(unittest.TestCase):
    """`Unrelated.CreateEffect()` 名字一样但命名空间不同。"""

    src = ('local s={}\n'
           'function s.f()\n'
           '\tlocal e=Unrelated.CreateEffect()\n'
           '\te:GetType()\n'
           'end\n'
           'return s\n')

    @classmethod
    def setUpClass(cls):
        cls.stmts = ra._statements(cls.src)
        cls.tops = ra.records_repr.mine_top_statements(cls.src)
        cls.fns = ra._functions(cls.src)

    def test_unrelated_namespace_is_not_an_effect_creation(self):
        record = ident('/functions/s.f/body/body/1/expr', chain_for(0, 1))
        row = ra.check_ident('script/audit.lua', record, self.stmts,
                             self.tops, self.fns)
        self.assertEqual(row['status'], 'recv_kind_differs')
        self.assertEqual(row['reason'], 'creation_receiver_not_effect')

    def test_production_gate_rejects_unrelated_namespace(self):
        self.assertFalse(cs.proven_creation(
            'script/audit.lua', '/functions/s.f/body/body/1',
            {'node': 'Call',
             'callee': {'node': 'Field',
                        'obj': {'node': 'Name', 'id': 'Unrelated'},
                        'name': 'CreateEffect'},
             'args': []}))


class ShadowedEffectNamespaceTests(unittest.TestCase):
    """局部把 `Effect` 遮蔽后，`Effect.CreateEffect` 不再有命名空间证据。"""

    src = ('local s={}\n'
           'function s.f()\n'
           '\tlocal Effect=Unrelated\n'
           '\tlocal e=Effect.CreateEffect()\n'
           '\te:GetType()\n'
           'end\n'
           'return s\n')

    @classmethod
    def setUpClass(cls):
        cls.stmts = ra._statements(cls.src)
        cls.tops = ra.records_repr.mine_top_statements(cls.src)
        cls.fns = ra._functions(cls.src)

    def test_shadowed_namespace_is_unjudged_not_agrees(self):
        record = ident('/functions/s.f/body/body/2/expr', chain_for(1, 2))
        row = ra.check_ident('script/audit.lua', record, self.stmts,
                             self.tops, self.fns)
        self.assertEqual(row['status'], 'recv_kind_unchecked')
        self.assertEqual(row['reason'], 'creation_receiver_unproven')


class ProvenCloneTests(unittest.TestCase):
    """真正的效果克隆必须继续被证明（正控制，防过度收紧）。"""

    src = ('local s={}\n'
           'function s.f(c)\n'
           '\tlocal e1=Effect.CreateEffect(c)\n'
           '\te1:SetType(EFFECT_TYPE_ACTIVATE)\n'
           '\tlocal e2=e1:Clone()\n'
           '\te2:SetCode(EFFECT_UPDATE_DEFENSE)\n'
           '\tlocal e3=Effect.Clone(e2)\n'
           '\te3:GetType()\n'
           'end\n'
           'return s\n')

    @classmethod
    def setUpClass(cls):
        cls.stmts = ra._statements(cls.src)
        cls.tops = ra.records_repr.mine_top_statements(cls.src)
        cls.fns = ra._functions(cls.src)

    def test_method_clone_of_effect_is_proven(self):
        record = ident('/functions/s.f/body/body/3/expr', chain_for(2, 3))
        row = ra.check_ident('script/audit.lua', record, self.stmts,
                             self.tops, self.fns)
        self.assertEqual(row['status'], 'agrees')
        self.assertEqual(row['local_name'], 'e2')

    def test_static_clone_of_effect_is_proven(self):
        record = ident('/functions/s.f/body/body/5/expr', chain_for(4, 5))
        row = ra.check_ident('script/audit.lua', record, self.stmts,
                             self.tops, self.fns)
        self.assertEqual(row['status'], 'agrees')
        self.assertEqual(row['local_name'], 'e3')


if __name__ == '__main__':
    unittest.main()
