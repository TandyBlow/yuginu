# -*- coding: utf-8 -*-
"""记录内容切片测试：路径对照、节点种类、常量/名字/字面量、负控制真实性。

本片固定两件事：位置解析的键名对照（V2 路径 → 独立 AST），以及「种类与常量必须
逐字段对齐」——不一致就报差异，不做模糊容忍。
"""
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[2] / 'docs/wire'
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import records_repr as rr  # noqa: E402

SRC = '''function s.op(e,tp)
\tlocal c=e:GetHandler()
\tlocal x=(c:IsFaceup() and c:IsType(TYPE_MONSTER))
\tif x then
\t\tDuel.SendtoGrave(c,REASON_EFFECT)
\tend
\tfor _,v in ipairs(t) do c:SetHint(v) end
end
s.material_setcode=0x1
'''


def record(ptr, **payload):
    return {'id': 'r', 'obligation': 'O-REPR-STRUCT',
            'evidence': {'source_ptr': ptr},
            'representations': [{'payload': payload}]}


class PathTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stmts = rr.mine_statements(SRC)
        cls.tops = rr.mine_top_statements(SRC)

    def check(self, ptr, **payload):
        return rr.check_record('script/x.lua', record(ptr, **payload),
                               self.stmts, self.tops)

    def test_statement_path_and_kind(self):
        row = self.check('/functions/s.op/body/body/0', node_kind='LocalAssign')
        self.assertEqual(row['status'], 'agrees')

    def test_expr_path_maps_invoke(self):
        row = self.check('/functions/s.op/body/body/0/values/0',
                         node_kind='Invoke')
        self.assertEqual(row['status'], 'agrees')

    def test_branch_body_block_wrapper(self):
        row = self.check('/functions/s.op/body/body/2/branches/0/body/body/0',
                         node_kind='CallStep')
        self.assertEqual(row['status'], 'agrees')

    def test_for_in_iter_expressions(self):
        row = self.check('/functions/s.op/body/body/3/iter_exprs/0',
                         node_kind='Call')
        self.assertEqual(row['status'], 'agrees')

    def test_top_body_path(self):
        row = self.check('/top_body/body/0', node_kind='Assign')
        self.assertEqual(row['status'], 'agrees')

    def test_invoke_name_uses_method(self):
        row = self.check('/functions/s.op/body/body/0/values/0',
                         node_kind='Invoke', name='GetHandler')
        self.assertEqual(row['status'], 'agrees')
        wrong = self.check('/functions/s.op/body/body/0/values/0',
                           node_kind='Invoke', name='Obj')
        self.assertEqual(wrong['status'], 'args_differ')

    def test_kind_mismatch_is_reported(self):
        row = self.check('/functions/s.op/body/body/0', node_kind='Invoke')
        self.assertEqual(row['status'], 'kind_differs')

    def test_const_ref_and_literal_are_compared(self):
        row = self.check('/functions/s.op/body/body/2/branches/0/body/body/0/expr/args/1',
                         node_kind='Name', const_ref='REASON_EFFECT')
        self.assertEqual(row['status'], 'agrees')
        row = self.check('/top_body/body/0/values/0', node_kind='Lit',
                         literal='0x1')
        self.assertEqual(row['status'], 'agrees')
        row = self.check('/top_body/body/0/values/0', node_kind='Lit',
                         literal='2')
        self.assertEqual(row['status'], 'args_differ')

    def test_unmapped_path_is_reported_not_guessed(self):
        row = self.check('/functions/s.op/body/body/0/nonexistent',
                         node_kind='Name')
        self.assertEqual(row['status'], 'path_not_comparable')


class NegativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stmts = rr.mine_statements(SRC)
        cls.tops = rr.mine_top_statements(SRC)
        cls.records = [record('/top_body/body/0', node_kind='Assign'),
                       record('/top_body/body/0/values/0', node_kind='Lit',
                              literal='0x1')]

    def test_claim_kind_control(self):
        case = rr.negative_claim_kind(self.records[0], self.stmts, self.tops)
        self.assertTrue(case['detected'])
        self.assertEqual(case['observed'], 'kind_differs')

    def test_change_literal_control(self):
        case = rr.negative_change_literal(self.records[1], self.stmts,
                                          self.tops)
        self.assertTrue(case['detected'])
        self.assertEqual(case['observed'], 'args_differ')

    def test_run_negatives_skips_when_no_fixture(self):
        cases = rr.run_negatives('script/x.lua',
                                 [record('/top_body/body/0',
                                         node_kind='Assign')],
                                 self.stmts, self.tops)
        self.assertTrue(cases['claim_kind@script/x.lua']['detected'])
        self.assertEqual(cases['change_literal@script/x.lua']['status'],
                         'no_fixture')


if __name__ == '__main__':
    unittest.main()
