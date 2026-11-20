# -*- coding: utf-8 -*-
"""Q-CONTRACT-DOMAIN：调用表达式的 domain_call_slot 兜底。"""
import unittest

from .. import closure_domain, closure_pool, closure_v2


class DomainSlotTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.rows = None
        for path, rows in closure_pool._ledger_groups({'script/c10928224.lua'}):
            cls.rows = {(row['path'], row['ptr']): row for row in rows}
            break

    def test_invoke_slot(self):
        ptr = ('/functions/c10928224.spcon/body/body/1/values/0')
        row = self.rows[('script/c10928224.lua', ptr)]
        record = closure_domain.build(
            row, {'id': 'x', 'obligation': 'O-DEP'}, {})
        payload = record['representations'][0]['payload']
        self.assertEqual(payload['endpoint'], 'IsExists')
        self.assertEqual(payload['call_ptr'], ptr)
        self.assertEqual(payload['receiver']['kind'], 'Name')
        self.assertEqual(len(payload['args']), 5)
        self.assertEqual(payload['args'][1]['literal'], 1)
        self.assertEqual(payload['args'][2]['value_kind'], 'lit')

    def test_non_call_is_not_claimed(self):
        ptr = '/functions/c10928224.spcon/body/body/1'
        row = self.rows[('script/c10928224.lua', ptr)]
        self.assertIsNone(closure_domain.build(
            row, {'id': 'x', 'obligation': 'O-DEP'}, {}))


if __name__ == '__main__':
    unittest.main()
