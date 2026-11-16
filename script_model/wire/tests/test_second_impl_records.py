# -*- coding: utf-8 -*-
"""记录可追溯性检查测试：指针截断、效果成员核对、反向控制不误报。

本片只验「记录指向的位置真实且同一构造」，因此测试也要固定它**不能**证明什么：
指针序号与独立序号一致移动时，检查必须不误报（`swap_statement_undetectable`）。
"""
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[2] / 'docs/wire'
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from second_impl import slice_shapes  # noqa: E402
from slice_stage import records_stage as stage, shapes_stage  # noqa: E402

SRC = '''function s.op(e,tp)
\tlocal c=e:GetHandler()
\tc:SetCode(EFFECT_UPDATE_ATTACK)
\tDuel.SendtoGrave(c,REASON_EFFECT)
end
s.material_setcode=0x1
'''

DOC = {
    'functions': {
        's.op': {'body': {'node': 'Block', 'body': [
            {'node': 'LocalAssign', 'span': 2, 'targets': [{}], 'values': [{}]},
            {'node': 'CallStep', 'span': 3, 'expr': {'node': 'Invoke'}},
            {'node': 'CallStep', 'span': 4, 'expr': {'node': 'Call'}},
        ]}},
    },
    'top_body': {'node': 'Block', 'body': [
        {'node': 'Assign', 'span': 6, 'targets': [{}], 'values': [{}]},
    ]},
    'effects': [{'node_id': 'e1', 'register': []}],
}


def record(ptr, sha='x'):
    return {'id': 'r', 'obligation': 'O-REPR-STRUCT',
            'evidence': {'source_ptr': ptr, 'source_sha256': sha}}


class TraceabilityTests(unittest.TestCase):
    def check(self, records, **kwargs):
        rows, _shapes = stage.check_script('script/x.lua', SRC, records, DOC,
                                           **kwargs)
        return rows

    def test_statement_pointer_matches_shape(self):
        row = self.check([record('/functions/s.op/body/body/1')])[0]
        self.assertEqual(row['status'], 'checked')
        self.assertTrue(row['construct_agrees'])
        self.assertTrue(row['span_in_range'])

    def test_expression_pointer_is_truncated_to_statement(self):
        row = self.check([record('/functions/s.op/body/body/1/expr')])[0]
        self.assertEqual(row['status'], 'checked')
        self.assertEqual(row['production_shape'], ['CallStep', 'invoke'])

    def test_top_body_pointer_and_deep_subpath(self):
        rows = self.check([record('/top_body/body/0'),
                           record('/top_body/body/0/values/0')])
        self.assertTrue(all(r['status'] == 'checked' for r in rows))

    def test_effect_pointer_uses_membership_not_index(self):
        ids = ['e1', 'e2']
        row = self.check([record('/effects/0')], effect_ids=ids)[0]
        self.assertTrue(row['construct_agrees'])
        rows = self.check([record('/effects/0')], effect_ids=[]) 
        self.assertEqual(rows[0]['status'], 'effect_missing_in_independent')

    def test_broken_pointer_is_reported(self):
        # 文档里不存在的序号/函数 → 指针不可落地
        row = self.check([record('/functions/s.op/body/body/99')])[0]
        self.assertEqual(row['status'], 'ptr_unresolvable')
        row = self.check([record('/functions/nope/body/body/0')])[0]
        self.assertEqual(row['status'], 'ptr_unresolvable')

    def test_index_beyond_independent_list_is_reported(self):
        # 生产文档有 3 条语句、独立侧只有 1 条（模拟独立侧缺语句）
        shapes = {'s.op': [['LocalAssign', 1, 1]]}
        rows, _ = stage.check_script(
            'script/x.lua', SRC, [record('/functions/s.op/body/body/2')], DOC,
            shapes_override=shapes)
        self.assertEqual(rows[0]['status'], 'index_out_of_range')

    def test_shape_difference_is_reported(self):
        # 声明 index 2 指向 Call 语句，而独立侧 index 2 是 CallStep(call) → 实际一致；
        # 换成 index 0（LocalAssign）与生产 Call 语句比较则不一致
        doc = {'functions': {'s.op': {'body': {'node': 'Block', 'body': [
            {'node': 'CallStep', 'span': 2, 'expr': {'node': 'Invoke'}},
            {'node': 'CallStep', 'span': 3, 'expr': {'node': 'Invoke'}},
            {'node': 'CallStep', 'span': 4, 'expr': {'node': 'Call'}},
        ]}}}, 'top_body': {'node': 'Block', 'body': []}, 'effects': []}
        rows, _shapes = stage.check_script('script/x.lua', SRC,
                                           [record('/functions/s.op/body/body/0')],
                                           doc)
        self.assertEqual(rows[0]['status'], 'construct_differs')


class DependencyTests(unittest.TestCase):
    def test_dep_key_with_three_and_four_segments(self):
        self.assertEqual(
            stage.split_dep_key('script/x.lua#/functions/s/body/body/1#O-DEP'),
            ('script/x.lua', '/functions/s/body/body/1', 'O-DEP'))
        self.assertEqual(
            stage.split_dep_key('script/x.lua#/a#O-TRIGGER#effect_code'),
            ('script/x.lua', '/a', 'O-TRIGGER'))

    def test_domain_ref_dependency_is_not_a_failure(self):
        record = {'deps': [{'domain_ref': {'domain_id': 'bit.band'},
                            'key': None, 'kind': 'function_domain'}]}
        rows = stage.check_deps(record, lambda path: None)
        self.assertEqual(rows[0]['status'], 'dep_domain_ref')
        self.assertEqual(rows[0]['domain'], 'bit.band')

    def test_unresolvable_dep_pointer_is_reported(self):
        record = {'deps': [{'key': 'script/x.lua#/nope/0#O-DEP'}]}
        rows = stage.check_deps(record, lambda path: {'functions': {}})
        self.assertEqual(rows[0]['status'], 'dep_ptr_unresolvable')

    def test_missing_dep_document_is_reported(self):
        record = {'deps': [{'key': 'script/x.lua#/a#O-DEP'}]}
        rows = stage.check_deps(record, lambda path: None)
        self.assertEqual(rows[0]['status'], 'dep_document_missing')


class NegativeTests(unittest.TestCase):
    def setUp(self):
        self.shapes = {name: [list(shape) for shape in rows]
                       for name, rows in slice_shapes.function_shapes(SRC).items()}

    def test_source_shape_shift_is_detected(self):
        case = stage.negative_source_shape_shift(self.shapes)
        self.assertTrue(case['shapes'])
        rows, _ = stage.check_script(
            'script/x.lua', SRC,
            [record('/functions/s.op/body/body/2')], DOC,
            shapes_override=case['shapes'])
        self.assertNotEqual(rows[0]['status'], 'checked')

    def test_broken_pointer_control_is_detected(self):
        import hashlib
        good = hashlib.sha256(SRC.encode('utf-8')).hexdigest()
        records = [record('/functions/s.op/body/body/0', good)]
        cases = stage.run_negatives('script/x.lua', SRC, records, DOC)
        self.assertTrue(cases['break_pointer']['detected'])
        self.assertTrue(cases['wrong_sha']['detected'])

    def test_consistent_index_shift_is_not_false_positive(self):
        import hashlib
        good = hashlib.sha256(SRC.encode('utf-8')).hexdigest()
        records = [record('/functions/s.op/body/body/0', good)]
        cases = stage.run_negatives('script/x.lua', SRC, records, DOC)
        self.assertFalse(cases['swap_statement_undetectable']['detected'])
        self.assertEqual(cases['swap_statement_undetectable']['expected'],
                         'not_detectable_by_traceability')


if __name__ == '__main__':
    unittest.main()
