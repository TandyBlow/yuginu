# -*- coding: utf-8 -*-
"""归因工具的自测：取值来源标签与合同方法集。"""
import unittest

from script_model.wire import closure_attr_src as src, closure_inputs, \
    closure_rules


class ValueLabelTests(unittest.TestCase):
    def test_clone_chain(self):
        node = {'node': 'Invoke', 'obj': {'node': 'Name', 'id': 'e1'},
                'method': 'Clone'}
        self.assertEqual(src.value_label(node, {'SetCode'}), 'clone_chain')

    def test_contract_method_is_not_labelled(self):
        node = {'node': 'Invoke', 'obj': {'node': 'Name', 'id': 'e'},
                'method': 'GetHandler'}
        self.assertIsNone(src.value_label(node, {'GetHandler'}))

    def test_out_of_contract_method(self):
        node = {'node': 'Call', 'callee': {'node': 'Field', 'name':
                                           'GetFieldGroup'}, 'args': []}
        self.assertEqual(src.value_label(node, {'GetCount'}),
                         'method_not_in_contract')

    def test_plain_value_has_no_label(self):
        self.assertIsNone(src.value_label({'node': 'Lit', 'value': 1},
                                          {'SetCode'}))
        self.assertIsNone(src.value_label(None, {'SetCode'}))


class EndpointSetTests(unittest.TestCase):
    def test_matches_frozen_primitives(self):
        rules = closure_rules.Rules(closure_inputs.load_contract())
        methods = src.endpoint_methods(rules)
        self.assertEqual(len(methods), len(
            rules.primitives['engine_endpoints']))
        self.assertIn('SetCode', methods)
        self.assertIn('GetHandler', methods)
        self.assertNotIn('Clone', methods)


if __name__ == '__main__':
    unittest.main()
