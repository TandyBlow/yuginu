# -*- coding: utf-8 -*-
"""库别名与查询绑定的作用域解析测试。

两处都属「同一合同规则、更宽的同一语义」：
- `aux` 是 `Auxiliary` 的全局别名（constant.lua 定义），handler 解析与
  IR-LIB-NS 都必须把两者视为同一命名空间；
- IR-LOCAL-QUERY 的绑定赋值可能写在 if/while 块里，不能只看函数体顶层。
"""
import unittest

from .. import closure_handler_bind as hb, closure_identity, closure_pool


class AuxAliasTests(unittest.TestCase):
    def test_aux_prefix_resolves_to_library_definition(self):
        row = {'path': 'script/c1.lua', 'ptr': '/functions/f/body/body/0',
               'function': 'f'}
        resolved = hb.resolve(row, 'aux.dscon')
        self.assertEqual(resolved['function'], 'Auxiliary.dscon')
        self.assertEqual(resolved['path'], 'script/utility.lua')

    def test_unknown_aux_member_is_not_resolved(self):
        row = {'path': 'script/c1.lua', 'ptr': '/functions/f/body/body/0',
               'function': 'f'}
        self.assertIsNone(hb.resolve(row, 'aux.no_such_helper'))

    def test_aux_receiver_proves_library_namespace(self):
        for path, rows in closure_pool._ledger_groups({'script/c10000.lua'}):
            row = next(r for r in rows
                       if r['ptr'] == '/functions/c10000.fselect/body/body/'
                                      '1/values/0/rhs')
        proof = closure_identity.prove(row)
        self.assertEqual(proof['rule_id'], 'IR-LIB-NS')
        self.assertEqual(proof['recv_kind'], 'Auxiliary')


class QueryBindingScopeTests(unittest.TestCase):
    def _row(self):
        for path, rows in closure_pool._ledger_groups(
                {'script/c10000090.lua'}):
            return next(r for r in rows
                        if r['function'] == 'c10000090.spop2' and
                        (r.get('callee') or {}).get('receiver_lexical') == 'g')
        raise AssertionError('fixture row missing')

    def test_binding_inside_branch_is_found(self):
        row = self._row()
        ptr = closure_identity._query_binding(row, 'c10000090.spop2', 'g')
        self.assertIsNotNone(ptr)
        self.assertIn('/branches/0/body/body/2/values/0', ptr)

    def test_unknown_variable_has_no_binding(self):
        row = self._row()
        self.assertIsNone(closure_identity._query_binding(
            row, 'c10000090.spop2', 'nope'))


if __name__ == '__main__':
    unittest.main()
