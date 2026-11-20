"""Per-fact ownership table integrity and closed-set derivation for round four onward."""
import json
import os
import tempfile
import unittest
from ..destroy2.closed_set import derive, write_residual
from ..destroy2.ownership import OWNERSHIP, OWNERSHIP_ROUTES, OWNERSHIP_ROUTE_META, SKIPPED
from ..destroy2.reviews116 import REVIEWS

# destroy-04 定稿的逐路由绑定行（fact 级表迁移时逐行与账本 join 核对过）
ROUND4_FACT_KEYS = ['D35699.0', 'D35699.1', 'D1580833.0', 'D1580833.1', 'D1953925.0', 'D1953925.1',
    'D2196767.0', 'D2196767.1', 'D2526224.0', 'D2526224.1', 'D2572890.0', 'D3611830.0', 'D3611830.1',
    'D3743515.0', 'D3743515.1', 'D8540986.0', 'D8540986.1', 'D9888196.0', 'D9888196.1', 'D10266279.0',
    'D10266279.1', 'D11232355.0', 'D11232355.1', 'D12670770.2', 'D12670770.1', 'D13331639.0',
    'D13331639.1', 'D14756848.0', 'D14756848.1', 'D14934922.0', 'D14934922.1', 'D15308295.0',
    'D15308295.1', 'D16313112.0', 'D16313112.2', 'D17151328.0', 'D17151328.1', 'D17473466.0',
    'D17473466.1']


class TestOwnershipRoutes(unittest.TestCase):
    def test_table_shape(self):
        # 表随轮次增长；四轮定稿值 41 由当轮 verify 字面量钉，本测试锁四轮成员与下界
        self.assertGreaterEqual(len(OWNERSHIP_ROUTES), 41)
        self.assertEqual(set(OWNERSHIP_ROUTES), set(OWNERSHIP_ROUTE_META))
        round4 = {(cid, fid) for (cid, fid) in OWNERSHIP_ROUTES if not fid.startswith('D3493058.')}
        self.assertTrue(round4 >= {(int(fid[1:-2]), fid) for fid in ROUND4_FACT_KEYS})
        for (cid, fid), group in OWNERSHIP_ROUTES.items():
            row, effect = group
            self.assertIsInstance(row, int)
            self.assertIsInstance(effect, int)

    def test_disjoint_from_other_tables(self):
        route_cards = {cid for cid, _ in OWNERSHIP_ROUTES}
        self.assertFalse(route_cards & set(OWNERSHIP), 'card-level and route-level tables stay disjoint')
        self.assertFalse(route_cards & set(REVIEWS))
        self.assertFalse(route_cards & set(SKIPPED))
        self.assertFalse(set(OWNERSHIP) & set(SKIPPED))
        # 跳过清单随轮次增长；轮次定稿值由当轮 verify 字面量钉，本测试只锁成员与下界
        self.assertGreaterEqual(len(SKIPPED), 8)
        for cid in [31386180, 38007649, 70355994, 72162751, 72427512, 62892347, 70488851, 5133471]:
            self.assertIn(cid, SKIPPED)


class TestClosedSetDerivation(unittest.TestCase):
    def _write_csv(self, path, fields, rows):
        import csv
        with open(path, 'w', encoding='utf-8', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)

    def test_derive_splits_population(self):
        bindings = [
            {'card_id': '1', 'fact_id': 'D1.0', 'schedule': 'operation_call_path', 'text_groups': '[[1,1],[1,2]]',
             'binding_method': 'manual_ownership_correspondence', 'binding_status': 'local_correspondence',
             'source_ref': 's::f:10:$.a'},
            {'card_id': '1', 'fact_id': 'D1.1', 'schedule': 'operation_call_path', 'text_groups': '[[1,1],[1,2]]',
             'binding_method': 'unresolved_ownership', 'binding_status': 'unresolved', 'source_ref': 's::f:20:$.b'},
            {'card_id': '2', 'fact_id': 'D2.0', 'schedule': 'deferred_callback_reference', 'text_groups': '[]',
             'binding_method': 'unresolved_ownership', 'binding_status': 'unresolved', 'source_ref': 's::g:5:$.c'},
            {'card_id': '3', 'fact_id': 'D3.0', 'schedule': 'operation_call_path', 'text_groups': '[[2,1]]',
             'binding_method': 'single_group_candidate_not_proof', 'binding_status': 'unresolved',
             'source_ref': 's::h:7:$.d'},
        ]
        diffs = [{'card_id': '1', 'raw_cohort': 'both'}, {'card_id': '2', 'raw_cohort': 'both'},
                 {'card_id': '3', 'raw_cohort': 'lua_only_raw'}]
        with tempfile.TemporaryDirectory() as tmp:
            bp, dp = os.path.join(tmp, 'b.csv'), os.path.join(tmp, 'd.csv')
            self._write_csv(bp, list(bindings[0]), bindings)
            self._write_csv(dp, list(diffs[0]), diffs)
            d = derive(bp, dp)
        self.assertEqual(len(d['population']), 2)
        self.assertEqual([r['fact_id'] for r in d['bound']], ['D1.0'])
        self.assertEqual([r['fact_id'] for r in d['residual']], ['D1.1'])
        self.assertEqual(d['residual'][0]['routes_per_card'], 2)
        self.assertEqual(d['residual'][0]['candidate_groups'], '[[1,1],[1,2]]')
        with tempfile.TemporaryDirectory() as tmp:
            rp = os.path.join(tmp, 'residual.csv')
            self.assertEqual(write_residual(rp, d), 1)


if __name__ == '__main__':
    unittest.main()
