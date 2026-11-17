# -*- coding: utf-8 -*-
"""通用指针映射：V2 字段名钉住 schema；语法形态的指针逐个预写。"""
import json
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[1]
ROOT = DOCS.parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import correspondence_map  # noqa: E402
from slice_stage import correspondence_calibration as calibration  # noqa: E402

SCHEMA = ROOT / 'format/schema/atom_effect_v2.schema.json'

SRC = """function M.f(c)
  local x = a and b(c)
  if c:m(1) then
    for i=1,2 do
      c:n(i)
    end
  else
    c:o()
  end
  return c:p()
end
"""


class SchemaPinTests(unittest.TestCase):

    def test_used_fields_exist_in_schema(self):
        defs = json.loads(SCHEMA.read_text(encoding='utf-8'))['$defs']
        used = {
            'FunctionDef': ['body'], 'Block': ['body'],
            'CallStep': ['expr'], 'LocalAssign': ['targets', 'values'],
            'Assign': ['targets', 'values'], 'ReturnStep': ['values'],
            'IfStep': ['branches', 'orelse'], 'Branch': ['cond', 'body'],
            'WhileStep': ['cond', 'body'], 'RepeatStep': ['body', 'cond'],
            'ForNumStep': ['start', 'stop', 'step', 'body'],
            'ForInStep': ['iter_exprs', 'body'], 'DoStep': ['body'],
            'Paren': ['expr'], 'FuncLit': ['body'],
            'TableLit': ['entries'], 'TableEntry': ['key', 'value'],
            'Field': ['obj'], 'DynIndex': ['obj', 'key'],
            'BinOp': ['lhs', 'rhs'], 'UnOp': ['operand'],
            'Call': ['callee', 'args'], 'Invoke': ['obj', 'args'],
        }
        for node, fields in used.items():
            self.assertIn(node, defs)
            properties = defs[node]['properties']
            for field in fields:
                self.assertIn(field, properties, f'{node}.{field}')


class PointerTests(unittest.TestCase):

    def setUp(self):
        self.result = correspondence_map.map_tree(SRC)
        self.by_ptr = {call['ptr']: call for call in self.result['calls']}

    def test_expected_call_pointers(self):
        base = '/functions/M.f/body/body'
        expected = {
            f'{base}/0/values/0/rhs', f'{base}/1/branches/0/cond',
            f'{base}/1/branches/0/body/body/0/body/body/0/expr',
            f'{base}/1/orelse/body/0/expr', f'{base}/2/values/0'}
        self.assertEqual(set(self.by_ptr), expected)

    def test_shapes_and_methods(self):
        base = '/functions/M.f/body/body'
        self.assertEqual(self.by_ptr[f'{base}/0/values/0/rhs']['shape'],
                         'name_call')
        self.assertEqual(self.by_ptr[f'{base}/1/branches/0/cond']['method'],
                         'm')
        self.assertEqual(
            self.by_ptr[f'{base}/1/branches/0/body/body/0/body/body/0/expr']
            ['stmt_line'], 5)

    def test_out_of_scope_table_name_field_is_not_mapped(self):
        result = correspondence_map.map_tree(
            'function f()\n local t={a=1}\n y:m(t)\nend\n')
        self.assertEqual([item['kind'] for item in result['unmapped']],
                         ['table_name_field'])
        self.assertEqual(len(result['calls']), 1)


class NodeKindTests(unittest.TestCase):

    def test_statement_and_expression_kinds(self):
        nodes = {(item['ptr'], item['v2_kind'])
                 for item in correspondence_map.map_tree(SRC)['nodes']}
        base = '/functions/M.f/body/body'
        for item in [(f'{base}/0', 'LocalAssign'),
                     (f'{base}/0/values/0', 'BinOp'),
                     (f'{base}/1', 'IfStep'),
                     (f'{base}/1/branches/0', 'Branch'),
                     (f'{base}/1/branches/0/cond', 'Invoke'),
                     (f'{base}/1/branches/0/body/body/0', 'ForNumStep'),
                     (f'{base}/2', 'ReturnStep'),
                     ('/functions/M.f', 'FunctionDef')]:
            self.assertIn(item, nodes)

    def test_nested_function_uses_func_path(self):
        src = ('function f()\n local function g()\n  y:m()\n end\n'
               ' g()\nend\n')
        nodes = {(item['ptr'], item['v2_kind'])
                 for item in correspondence_map.map_tree(src)['nodes']}
        base = '/functions/f/body/body/0'
        self.assertIn((base, 'LocalFuncDef'), nodes)
        self.assertIn((f'{base}/func', 'FuncLit'), nodes)
        self.assertIn((f'{base}/func/body/body/0/expr', 'Invoke'), nodes)


class CalibrationCheckTests(unittest.TestCase):

    def _case(self):
        call = {'ptr': '/functions/f/body/body/0/expr', 'stmt_line': 2,
                'shape': 'field_call'}
        site = {'shape': 'field_call', 'method': 'RDComplete',
                'receiver': 'Duel'}
        row = {'ptr': call['ptr'], 'node_kind': 'Call', 'span': 2,
               'callee': {'form': 'field', 'receiver_lexical': 'Duel',
                          'method': 'RDComplete'},
               'translation': [{'obligation': 'O-REPR-STRUCT', 'id': 'k'}]}
        record = {'id': 'k', 'obligation': 'O-REPR-STRUCT',
                  'evidence': {'source_ptr': call['ptr'], 'source_sha256': 's'},
                  'representations': [{'kind': 'struct_slot', 'payload': {
                      'node_kind': 'Call', 'child_keys': ['callee', 'args']}}]}
        return call, site, row, record

    def test_clean_site(self):
        call, site, row, record = self._case()
        result = calibration.check_site(site, call, {row['ptr']: row},
                                        [record], 's')
        self.assertEqual(result['status'], 'proven')
        self.assertEqual(result['content'], 'proven')

    def test_wrong_form_is_disproven(self):
        call, site, row, record = self._case()
        row['callee']['form'] = 'chained_call'
        result = calibration.check_site(site, call, {row['ptr']: row},
                                        [record], 's')
        self.assertIn('T2_form_mismatch', result['exits'])
        self.assertEqual(result['status'], 'disproven')

    def test_missing_record_is_content_failure(self):
        call, site, row, _ = self._case()
        result = calibration.check_site(site, call, {row['ptr']: row}, [], 's')
        self.assertIn('T3_record_absent', result['exits'])
        self.assertEqual(result['content'], 'failed')


if __name__ == '__main__':
    unittest.main()
