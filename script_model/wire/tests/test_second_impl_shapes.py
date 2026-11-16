# -*- coding: utf-8 -*-
"""语句形状切片测试：形状口径、生产侧映射、负控制检出。

期望值全部从固定源码/固定形状元组写死，不从生产答案反推。
"""
import pathlib
import sys
import unittest
import zipfile

DOCS = pathlib.Path(__file__).resolve().parents[2] / 'docs/wire'
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from second_impl import lua_parse_stmt, slice_shapes  # noqa: E402
from slice_stage import shapes_stage  # noqa: E402

ZIP = pathlib.Path('D:/software/MDPro3/Data/script.zip')

FIXTURE = '''function s.a(c)
\tDuel.SendtoGrave(c,REASON_EFFECT)
\tlocal x,y=1,2
\tx,y=y,x
\tif c then a() elseif x then b() else e() end
\tfor i=1,3 do c:SetHint(i) end
\tfor _,v in ipairs(t) do c:Foo() end
\twhile true do c:Bar() end
\trepeat c:Baz() until true
\tdo local z=1 end
\tc:Run()
\treturn 1,2
end
s.b=function(c) return c end
local function helper(c) return c end
'''


class TopShapeTests(unittest.TestCase):
    def test_top_level_excludes_function_definitions(self):
        src = ('local s,id=GetID()\n'
               's.material_setcode=0x1093\n'
               'function s.initial_effect(c)\n'
               '\treturn\n'
               'end\n'
               's.filter=function(c) return c end\n')
        self.assertEqual(slice_shapes.top_shapes(src),
                         [('LocalAssign', 2, 1), ('Assign', 1, 1)])

    def test_top_level_compare_reports_length_mismatch(self):
        mine = [('Assign', 1, 1), ('LocalAssign', 1, 1)]
        doc = {'top_body': {'node': 'Block', 'body': [
            {'node': 'Assign', 'targets': [{}], 'values': [{}]}]}}
        row = shapes_stage.compare_top('script/x.lua', mine, doc)
        self.assertFalse(row['shape_agree'])
        self.assertFalse(row['length_agree'])
        self.assertIsNone(row['first_difference'])


class ShapeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.shapes = slice_shapes.function_shapes(FIXTURE)

    def test_all_statement_kinds_are_shaped(self):
        self.assertEqual(self.shapes['s.a'], [
            ('CallStep', 'call'), ('LocalAssign', 2, 2), ('Assign', 2, 2),
            ('IfStep', 2, True), ('ForNumStep',), ('ForInStep', 2),
            ('WhileStep',), ('RepeatStep',), ('DoStep',),
            ('CallStep', 'invoke'), ('ReturnStep', 2)])
        self.assertEqual(self.shapes['s.b'], [('ReturnStep', 1)])
        self.assertEqual(self.shapes['helper'], [('ReturnStep', 1)])

    def test_else_flag_is_separate_from_condition_count(self):
        ifs = [s for s in self.shapes['s.a'] if s[0] == 'IfStep']
        self.assertEqual(ifs, [('IfStep', 2, True)])

    def test_production_shape_reader_maps_same_vocabulary(self):
        doc = {'functions': {'s.a': {'body': {'node': 'Block', 'body': [
            {'node': 'CallStep', 'expr': {'node': 'Invoke'}},
            {'node': 'LocalAssign', 'targets': [{}], 'values': [{}]},
            {'node': 'ReturnStep', 'values': [{}, {}]},
            {'node': 'IfStep', 'branches': [{}], 'orelse': {'node': 'Block'}},
            {'node': 'ForInStep', 'targets': ['v']},
            {'node': 'RepeatStep'},
        ]}}}}
        self.assertEqual(shapes_stage.prod_shapes(doc), {'s.a': [
            ('CallStep', 'invoke'), ('LocalAssign', 1, 1),
            ('ReturnStep', 2), ('IfStep', 1, True), ('ForInStep', 1),
            ('RepeatStep',)]})

    def test_compare_reports_first_difference(self):
        doc = {'functions': {'s.b': {'body': {'node': 'Block', 'body': [
            {'node': 'ReturnStep', 'values': [{}, {}]}]}}}}
        rows = shapes_stage.compare_script('script/x.lua',
                                           {'s.b': [('ReturnStep', 1)]}, doc)
        self.assertEqual(rows[0]['shape_agree'], False)
        self.assertEqual(rows[0]['first_difference'],
                         {'index': 0, 'independent': ['ReturnStep', 1],
                          'production': ['ReturnStep', 2]})

    def test_negatives_are_detected(self):
        doc = {'functions': {'s.a': {'body': {'node': 'Block', 'body': [
            {'node': 'CallStep', 'expr': {'node': 'Invoke'}},
            {'node': 'LocalAssign', 'targets': [{}], 'values': [{}]},
            {'node': 'Assign', 'targets': [{}], 'values': [{}]},
            {'node': 'IfStep', 'branches': [{}, {}], 'orelse': {}},
            {'node': 'ForNumStep'}, {'node': 'ForInStep', 'targets': [1, 2]},
            {'node': 'WhileStep'}, {'node': 'RepeatStep'},
            {'node': 'DoStep'},
            {'node': 'CallStep', 'expr': {'node': 'Invoke'}},
            {'node': 'ReturnStep', 'values': [{}, {}]}]}}}}
        cases = shapes_stage.run_negatives('script/x.lua', self.shapes, doc)
        self.assertTrue(cases['drop_statement']['detected'])
        self.assertTrue(cases['swap_branch_count']['detected'])
        self.assertTrue(cases['invent_function']['detected'])

    def test_real_script_shapes_are_stable(self):
        archive = zipfile.ZipFile(str(ZIP))
        src = archive.read('script/c10000.lua').decode('utf-8')
        shapes = slice_shapes.function_shapes(src)
        self.assertEqual(shapes['c10000.initial_effect'][:3],
                         [('CallStep', 'invoke'), ('LocalAssign', 1, 1),
                          ('CallStep', 'invoke')])
        self.assertEqual(shapes['c10000.rfilter'], [('ReturnStep', 1)])


if __name__ == '__main__':
    unittest.main()
