# -*- coding: utf-8 -*-
"""字面量切片测试：值口径、拼写与值分离、负控制真实性。

固定三件事：
1. 值口径：整数与浮点分开（`1` ≠ `1.0`），十六进制按整数读，布尔/nil 单列；
2. 字符串不进入值对账（生产把成员名也编成字符串 Lit，编码差异不是值差异）；
3. `respell_same_value` 只改拼写、值必须仍然一致——这是「值与拼写分开」的证明。
"""
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[2] / 'docs/wire'
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from second_impl import lua_parse_stmt, slice_literals as sl  # noqa: E402
from slice_stage import literals_stage as stage  # noqa: E402

SRC = '''function s.a(c)
\tlocal x=0x1F
\tlocal y=31
\tlocal z=1.0
\tif c then return true end
\treturn nil
end
'''


class LiteralValueTests(unittest.TestCase):
    def test_hex_and_decimal_have_same_value_different_spelling(self):
        lits = sl.function_literals(SRC)['s.a']
        values = sorted(sl.value_key(v) for v, _k, _t in lits)
        self.assertIn('int:31', values)
        self.assertEqual(values.count('int:31'), 2)  # 0x1F 与 31 都归一为 int 31
        kinds = sorted(k for _v, k, t in lits if t in ('0x1F', '31'))
        self.assertEqual(kinds, ['decimal', 'hex'])

    def test_float_is_not_merged_with_int(self):
        lits = sl.function_literals(SRC)['s.a']
        keys = [sl.value_key(v) for v, _k, _t in lits]
        self.assertIn('float:1.0', keys)
        self.assertNotIn('int:1', keys)

    def test_bool_and_nil_are_distinct(self):
        lits = sl.function_literals(SRC)['s.a']
        keys = [sl.value_key(v) for v, _k, _t in lits]
        self.assertIn('bool:True', keys)
        self.assertIn('nil', keys)

    def test_spelling_loss_counts_only_value_bearing_literals(self):
        loss = sl.spelling_loss(sl.function_literals(SRC))
        self.assertEqual(loss['spelling_differs_from_value'], 1)  # 0x1F
        self.assertEqual(loss['samples'][0]['kind'], 'hex')

    def test_strings_are_not_compared_in_values(self):
        src = 'function s.b(c)\n\treturn c:IsCode("123")\nend\n'
        mine = sl.function_literals(src)
        doc = {'functions': {'s.b': {'body': {'node': 'Block', 'body': [
            {'node': 'ReturnStep', 'values': [
                {'node': 'Invoke', 'obj': {'node': 'Name', 'id': 'c'},
                 'method': 'IsCode',
                 'args': [{'node': 'Lit', 'value': '123'}]}]}]}}}}
        rows = stage.compare_script('script/x.lua', mine, doc)
        self.assertTrue(rows[0]['values_agree'])
        self.assertEqual(rows[0]['independent_literals'], 0)


class LiteralNegativeTests(unittest.TestCase):
    def doc(self):
        return {'functions': {'s.a': {'body': {'node': 'Block', 'body': [
            {'node': 'ReturnStep', 'values': [
                {'node': 'Lit', 'value': 31},
                {'node': 'Lit', 'value': 31},
                {'node': 'Lit', 'value': 1.0},
                {'node': 'Lit', 'value': True},
                {'node': 'Lit', 'value': None}]}]}}}}

    def test_change_drop_and_respell(self):
        mine = sl.function_literals(SRC)
        cases = stage.run_negatives('script/x.lua', mine, self.doc())
        self.assertTrue(cases['change_value']['detected'])
        self.assertTrue(cases['drop_literal']['detected'])
        self.assertTrue(cases['respell_same_value']['detected'])
        # respell 的期望是「值仍然一致」，检出含义与其它两项相反
        self.assertEqual(cases['respell_same_value']['expected'],
                         'values_still_agree')

    def test_no_fixture_is_reported_not_as_detected(self):
        mine = {'s.empty': [((True, 1), 'decimal', '1')]}
        doc = {'functions': {'s.empty': {'body': {'node': 'Block', 'body': [
            {'node': 'Lit', 'value': 1}]}}}}
        cases = stage.run_negatives('script/x.lua', mine, doc)
        self.assertEqual(cases['respell_same_value']['status'], 'no_fixture')
        self.assertFalse(cases['respell_same_value']['detected'])


if __name__ == '__main__':
    unittest.main()
