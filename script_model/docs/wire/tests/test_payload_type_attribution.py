# -*- coding: utf-8 -*-
"""字段类型违规归因：三类计数与 effect_binding 成因分类。"""
import json
import pathlib
import sys
import tempfile
import unittest
import zipfile

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import payload_type_attribution as attr  # noqa: E402

PATH = 'script/c1.lua'
SRC = ('function f(c,g)\n'
       ' local e1=Effect.CreateEffect(c)\n'
       ' local e4=aux.AddRitual(c)\n'
       ' e1:SetType(EFFECT_TYPE_IGNITION)\n'
       ' if c then\n'
       '  local e2=Effect.CreateEffect(c)\n'
       '  e2:SetCode(EFFECT_TEST)\n'
       ' end\n'
       ' local e3=e1:Clone()\n'
       ' e3:SetCode(EFFECT_CLONE)\n'
       ' g:SetCode(EFFECT_PARAM)\n'
       ' t.e:SetCode(EFFECT_FIELD)\n'
       ' e4:SetCode(EFFECT_OTHER)\n'
       'end\n')


def _decl(ptr, binding=None, arg=None):
    return {'representations': [{
        'kind': 'decl_slot',
        'identity': {'path': PATH, 'function': 'f'},
        'payload': {'role': 'effect_code_contextual', 'effect_binding': binding,
                    'arg': arg or {'value_kind': 'lit', 'literal': 1,
                                   'parent_struct': {}}}}],
        'evidence': {'source_ptr': ptr}}


def _other(kind, payload):
    return {'representations': [{'kind': kind,
                                 'identity': {'path': PATH, 'function': 'f'},
                                 'payload': payload}],
            'evidence': {'source_ptr': '/functions/f/body/body/3/expr'}}


def _records():
    base = '/functions/f/body/body/'
    return [
        _decl(base + '3/branches/0/body/body/1/expr'),  # nested create
        _decl(base + '5/expr'),  # clone
        _decl(base + '6/expr'),  # parameter
        _decl(base + '7/expr'),  # field receiver
        _decl(base + '8/expr'),  # library-returned effect
        _decl(base + '2/expr'),  # top-level create, record still null
        _decl(base + '2/expr', binding='/functions/f/body/body/0/values/0',
              arg={'value_kind': 'const_ref', 'const_ref': 'EFFECT_X',
                   'parent_struct': None}),
        _other('identity_proof', {'rule_id': 'IR-ALIAS', 'chain': ['/a', '/b'],
                                  'recv_kind': 'Param'}),
        _other('identity_proof', {'rule_id': 'IR-LIB-NS', 'chain': ['/a'],
                                  'recv_kind': 'EngineNS'}),
        _other('limit_slot', {'count': 1, 'code_expr': None,
                              'scope_flags': []}),
        _other('limit_slot', {'count': 1,
                              'code_expr': {'value_kind': 'const_ref',
                                            'const_ref': 'EFFECT_COUNT_CODE_OATH',
                                            'ptr': '/x'},
                              'scope_flags': []}),
    ]


class AttributionTests(unittest.TestCase):

    def test_counts_and_causes(self):
        with tempfile.TemporaryDirectory() as root:
            root = pathlib.Path(root)
            zip_path = root / 'scripts.zip'
            with zipfile.ZipFile(zip_path, 'w') as archive:
                archive.writestr(PATH, SRC)
                archive.writestr('script/constant.lua', '')
            records = root / 'delivery' / 'records'
            records.mkdir(parents=True)
            lines = [json.dumps(row) for row in _records()]
            (records / 'c1.lua.jsonl').write_text('\n'.join(lines) + '\n',
                                                  encoding='utf-8')
            totals = attr.run(root / 'delivery', zip_path, root / 'out')[
                'totals']
        self.assertEqual(totals['decl_effect_binding_null'], 6, dict(totals))
        self.assertEqual(totals['decl_binding_nested_create'], 1)
        self.assertEqual(totals['decl_binding_clone_creation'], 1)
        self.assertEqual(totals['decl_binding_no_assignment_in_function'], 1)
        self.assertEqual(totals['decl_binding_non_lexical_receiver'], 1)
        self.assertEqual(totals['decl_binding_local_assignment_other'], 1)
        self.assertEqual(totals['decl_binding_top_create_would_bind'], 1)
        self.assertEqual(totals['decl_parent_struct_missing'], 1)
        self.assertEqual(totals['ident_recv_kind_outside_enum'], 1)
        self.assertEqual(totals['limit_code_expr_null'], 1)

    def test_rule_breakdown(self):
        with tempfile.TemporaryDirectory() as root:
            root = pathlib.Path(root)
            zip_path = root / 'scripts.zip'
            with zipfile.ZipFile(zip_path, 'w') as archive:
                archive.writestr(PATH, SRC)
                archive.writestr('script/constant.lua', '')
            records = root / 'delivery' / 'records'
            records.mkdir(parents=True)
            lines = [json.dumps(row) for row in _records()]
            (records / 'c1.lua.jsonl').write_text('\n'.join(lines) + '\n',
                                                  encoding='utf-8')
            payload = attr.run(root / 'delivery', zip_path, root / 'out')
        self.assertEqual(payload['by_rule'], {'IR-ALIAS|Param': 1})


if __name__ == '__main__':
    unittest.main()
