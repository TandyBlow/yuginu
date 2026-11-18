# -*- coding: utf-8 -*-
"""作用域与「证明范围」测试：名字可见性按使用点算；有依据 ≠ 种类已证明。"""
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[2] / 'docs/wire'
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import full_pool_content as fpc  # noqa: E402
from slice_stage import records_scope as scope  # noqa: E402

SRC = '''function s.f(c,e,tp)
\tlocal a=Duel.GetMatchingGroup(nil,tp,LOCATION_DECK,0,nil)
\tif c then
\t\tlocal a=e:GetHandler()
\t\treturn a:GetCount()
\tend
\treturn a, Duel.GetTurnCount()
end
'''


def ident(ptr, rule, recv):
    return {'id': 'i', 'obligation': 'O-IDENT',
            'evidence': {'source_ptr': ptr},
            'representations': [{'payload': {'rule_id': rule,
                                             'recv_kind': recv,
                                             'chain': [ptr]}}]}


class ScopeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        view = fpc.load_view(SRC)
        cls.fn = view['functions']['s.f']
        cls.view = view

    def test_parameter_is_visible_everywhere(self):
        self.assertIn('c', scope.params(self.fn))
        self.assertTrue(scope.shadowed(self.fn, 'c', 6))

    def test_inner_local_only_visible_after_declaration(self):
        # 内层 `local a=e:GetHandler()` 在第 4 行；用它之后的 a 应绑定到内层
        visible_inner = scope.visible_locals(self.fn, 5)
        self.assertIn('a', visible_inner)
        inner = scope.binding(self.fn, 'a', 5)
        self.assertIsNotNone(inner)
        self.assertEqual(inner[0], 4)

    def test_before_declaration_binding_is_the_outer_one(self):
        outer = scope.binding(self.fn, 'a', 3)
        self.assertIsNotNone(outer)
        self.assertEqual(outer[0], 2)

    def test_unknown_name_is_not_shadowed(self):
        self.assertFalse(scope.shadowed(self.fn, 'Duel', 6))


class GroundingIsNotProofTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.view = fpc.load_view(SRC)
        cls.names = {}
        cls.returns = {}

    def run_ident(self, record):
        rows = fpc.check_script('p', [record], self.view, self.names,
                                lambda _p: None, {}, self.returns)
        return rows[0]

    def test_parameter_receiver_is_grounded_by_contract_abi(self):
        row = self.run_ident(ident('/functions/s.f/body/body/1/branches/0/cond',
                                   'IR-PARAM-SELF', 'Card'))
        self.assertEqual(row['status'], 'agrees')
        self.assertEqual(row['expected_kind'], 'Card')

    def test_claimed_kind_must_match_contract_abi(self):
        card = self.run_ident(ident('/functions/s.f/body/body/1/branches/0/cond',
                                    'IR-PARAM-SELF', 'Card'))
        effect = self.run_ident(ident('/functions/s.f/body/body/1/branches/0/cond',
                                      'IR-PARAM-SELF', 'Effect'))
        self.assertEqual(card['status'], 'agrees')
        self.assertEqual(effect['status'], 'recv_kind_differs')

    def test_unbound_receiver_is_reported(self):
        row = self.run_ident(ident('/functions/s.f/body/body/2/exprs/1/callee/obj',
                                   'IR-PARAM-SELF', 'Card'))
        self.assertEqual(row['status'], 'receiver_unbound')


if __name__ == '__main__':
    unittest.main()
