# -*- coding: utf-8 -*-
"""形参与绑定切片测试：形参口径、变长标记、别名形态、负控制真实性。

关键边界：形参一致 ≠ 签名一致——生产 `params` 不含 `...`，所以「变长」只能单边统计。
"""
import pathlib
import sys
import unittest
import zipfile

DOCS = pathlib.Path(__file__).resolve().parents[2] / 'docs/wire'
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from second_impl import lua_parse_stmt, slice_binding as sb  # noqa: E402
from slice_stage import binding_stage as stage  # noqa: E402

ZIP = pathlib.Path('D:/software/MDPro3/Data/script.zip')

SRC = '''function s.a(e,tp,eg)
\tlocal c=e:GetHandler()
\tlocal x=1
\tlocal y=c
\treturn c
end
s.b=function(c) return c end
local function helper(c,d) return c end
'''


class SignatureTests(unittest.TestCase):
    def test_params_and_vararg_are_both_recorded(self):
        sig = sb.function_signatures(SRC + 'function s.z(...) return end\n')
        self.assertEqual(sig['s.a']['params'], ['e', 'tp', 'eg'])
        self.assertFalse(sig['s.a']['vararg'])
        self.assertTrue(sig['s.z']['vararg'])
        self.assertEqual(sig['s.z']['params'], [])

    def test_named_function_vararg_is_preserved(self):
        archive = zipfile.ZipFile(str(ZIP))
        src = archive.read('script/utility.lua').decode('utf-8')
        sig = sb.function_signatures(src)
        self.assertTrue(sig['Auxiliary.AND']['vararg'])
        self.assertEqual(sig['Auxiliary.AND']['params'], [])

    def test_assignment_form_function_is_indexed(self):
        sig = sb.function_signatures(SRC)
        self.assertEqual(sig['s.b']['params'], ['c'])
        self.assertEqual(sig['helper']['params'], ['c', 'd'])

    def test_local_aliases_record_rhs_shape(self):
        aliases = sb.local_aliases(SRC)
        rows = {row['target']: row for row in aliases['a']}
        self.assertEqual(rows['c']['rhs_kind'], 'invoke')
        self.assertEqual(rows['c']['rhs_text'], 'e:GetHandler()')
        self.assertEqual(rows['x']['rhs_kind'], 'literal')
        self.assertEqual(rows['y']['rhs_kind'], 'name')

    def test_summary_counts_are_source_side_only(self):
        summary = sb.summarize(sb.function_signatures(SRC), sb.local_aliases(SRC))
        self.assertEqual(summary['functions'], 3)
        self.assertEqual(summary['params'], 6)  # 3+1+2
        self.assertEqual(summary['aliases'], 3)


class CompareTests(unittest.TestCase):
    def doc(self):
        return {'functions': {
            's.a': {'params': ['e', 'tp', 'eg'], 'body': {}},
            's.b': {'params': ['c'], 'body': {}},
            'helper': {'params': ['c', 'd'], 'body': {}}}}

    def test_compare_reports_agreement_and_missing(self):
        mine = sb.function_signatures(SRC)
        rows = {row['function']: row for row in
                stage.compare_script('script/x.lua', mine, self.doc())}
        self.assertTrue(rows['s.a']['params_agree'])
        self.assertEqual(rows['s.a']['status'], 'compared')
        self.assertFalse(rows['s.a']['vararg'])

    def test_param_difference_is_located(self):
        mine = sb.function_signatures(SRC)
        mine['s.a']['params'] = ['e', 'tp', 'wrong']
        row = next(r for r in stage.compare_script('script/x.lua', mine,
                                                   self.doc())
                   if r['function'] == 's.a')
        self.assertFalse(row['params_agree'])
        self.assertEqual(row['first_difference'],
                         {'index': 2, 'independent': 'wrong',
                          'production': 'eg'})

    def test_length_difference_has_no_index(self):
        mine = sb.function_signatures(SRC)
        mine['s.a']['params'] = ['e', 'tp']
        row = next(r for r in stage.compare_script('script/x.lua', mine,
                                                   self.doc())
                   if r['function'] == 's.a')
        self.assertFalse(row['params_agree'])
        self.assertIsNone(row['first_difference'])

    def test_negatives_are_detected(self):
        mine = sb.function_signatures(SRC)
        cases = stage.run_negatives('script/x.lua', mine, self.doc())
        self.assertTrue(cases['drop_param']['detected'])
        self.assertTrue(cases['rename_param']['detected'])
        self.assertTrue(cases['invent_function']['detected'])


if __name__ == '__main__':
    unittest.main()
