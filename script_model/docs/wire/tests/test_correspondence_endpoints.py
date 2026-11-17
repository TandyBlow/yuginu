# -*- coding: utf-8 -*-
"""合同终点表：冒号/点号/裸调用，库别名解析，lua_std 入表。"""
import json
import pathlib
import sys
import tempfile
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import correspondence_data  # noqa: E402

CONTRACT = {
    'engine_endpoints': [{'id': 'PC-SET-VALUE', 'sig': 'e:SetValue(v)'}],
    'lib_domain_functions': [{'id': 'PC-AUX-ADDCODELIST',
                              'sig': 'aux.AddCodeList(c,...)',
                              'kind': 'lib_function',
                              'domain': 'Auxiliary.AddCodeList'}],
    'lua_std_primitives': [{'id': 'PC-IPAIRS', 'sig': 'ipairs(t)',
                            'kind': 'lua_std'}]}


class EndpointMapTests(unittest.TestCase):

    def test_maps(self):
        with tempfile.TemporaryDirectory() as root:
            target = pathlib.Path(root) / 'contract.json'
            target.write_text(json.dumps(CONTRACT), encoding='utf-8')
            maps = correspondence_data.contract_all_endpoints(
                target, {'aux': 'Auxiliary'})
        self.assertEqual(maps['colon']['SetValue']['id'], 'PC-SET-VALUE')
        self.assertEqual(maps['dot']['aux.AddCodeList']['domain_id'],
                         'Auxiliary.AddCodeList')
        self.assertEqual(maps['dot']['Auxiliary.AddCodeList']['id'],
                         'PC-AUX-ADDCODELIST')
        self.assertEqual(maps['bare']['ipairs']['id'], 'PC-IPAIRS')


if __name__ == '__main__':
    unittest.main()
