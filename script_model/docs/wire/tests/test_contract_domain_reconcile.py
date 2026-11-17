# -*- coding: utf-8 -*-
"""合同外方法口径对账：方法名提取、结构单覆盖筛选、合同方法集。"""
import json
import pathlib
import sys
import tempfile
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import contract_domain_reconcile as rec  # noqa: E402


class MethodTests(unittest.TestCase):

    def test_method_of(self):
        self.assertEqual(rec.method_of('c:RegisterEffect(e[,r])'),
                         'RegisterEffect')
        self.assertEqual(rec.method_of('aux.AddCodeList(c,...)'),
                         'AddCodeList')
        self.assertEqual(rec.method_of('getmetatable(o)'), 'getmetatable')


class StructureTests(unittest.TestCase):

    def test_structure_only(self):
        rows = [
            {'path': 'script/c1.lua', 'ptr': '/a', 'verdict': 'record_same_ptr',
             'other_obligations': ['O-REPR-STRUCT']},
            {'path': 'script/c1.lua', 'ptr': '/b', 'verdict': 'record_exact',
             'other_obligations': None},
            {'path': 'script/c2.lua', 'ptr': '/c', 'verdict': 'record_same_ptr',
             'other_obligations': ['O-IDENT', 'O-REPR-STRUCT']},
        ]
        with tempfile.TemporaryDirectory() as root:
            target = pathlib.Path(root) / 'instances.jsonl'
            target.write_text('\n'.join(json.dumps(row) for row in rows) + '\n',
                              encoding='utf-8')
            found = rec.structure_only(target)
        self.assertEqual(dict(found), {'script/c1.lua': ['/a']})


class ContractTests(unittest.TestCase):

    def test_contract_methods(self):
        data = {'engine_endpoints': [{'sig': 'c:RegisterEffect(e)'}],
                'lib_domain_functions': [{'sig': 'aux.TRUE()'}],
                'lib_refs_non_domain': [], 'lua_std_primitives': []}
        with tempfile.TemporaryDirectory() as root:
            target = pathlib.Path(root) / 'contract.json'
            target.write_text(json.dumps(data), encoding='utf-8')
            methods = rec.contract_methods(target)
        self.assertEqual(methods, {'RegisterEffect', 'TRUE'})


if __name__ == '__main__':
    unittest.main()
