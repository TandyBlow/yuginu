"""Round-seven table integrity: same-shape tranche continuation."""
import sys
import unittest
from pathlib import Path
from ..destroy2.closed_set import load_frozen_ownership
from ..destroy2.ownership import OWNERSHIP, OWNERSHIP_ROUTES, OWNERSHIP_ROUTE_META, SKIPPED
from ..destroy2.reviews116 import REVIEWS

# 本轮定稿：路由级表 137 条（六轮 103 + 本轮 34），卡级 35 不变，跳过 12
ROUND7_ROUTE_TOTAL = 137
ROUND7_SKIP_TOTAL = 12
ROUND7_NEW_ROUTE_CARDS = ['56322832', '57624336', '57793869', '58153103', '58672736', '59712426',
    '61465001', '61529473', '64182380', '64398890', '64867422', '70117791', '70569684', '70771599',
    '71801447', '73193552', '75180828']


class TestRoundSevenTable(unittest.TestCase):
    def test_table_shape(self):
        # 表随轮次增长；七轮定稿值 137 由当轮 verify 字面量钉，本测试锁七轮成员与下界
        self.assertGreaterEqual(len(OWNERSHIP_ROUTES), ROUND7_ROUTE_TOTAL)
        self.assertEqual(set(OWNERSHIP_ROUTES), set(OWNERSHIP_ROUTE_META))
        self.assertEqual(len(OWNERSHIP), 35)

    def test_new_tranche_cards_each_have_two_routes(self):
        for cid in ROUND7_NEW_ROUTE_CARDS:
            routes = [k for k in OWNERSHIP_ROUTES if k[0] == int(cid)]
            self.assertEqual(len(routes), 2, cid)
            self.assertEqual(len({OWNERSHIP_ROUTES[k] for k in routes}), 2, f'{cid} two distinct groups')

    def test_skip_accounting(self):
        self.assertGreaterEqual(len(SKIPPED), ROUND7_SKIP_TOTAL)
        self.assertIn(68077936, SKIPPED)
        route_cards = {cid for cid, _ in OWNERSHIP_ROUTES}
        self.assertFalse(route_cards & set(SKIPPED))
        self.assertFalse(route_cards & set(REVIEWS))
        self.assertFalse(route_cards & set(OWNERSHIP))


    def test_frozen_load_immune_to_live_routes_growth(self):
        # P1 回归：活 routes_67 增长后，冻结加载仍为本轮定稿 137/12，且活模块身份还原
        from ..destroy2 import routes_67 as live
        RUN = Path(__file__).resolve().parents[3] / 'docs/tasks/atom-contract-v2/runs/20261022-destroy-07'
        original = live.entries
        live.entries = lambda: list(original()) + [(9999999, 'D9999999.0', 1, 'f', (1, 1), '$.x')]
        try:
            routes, meta, skipped = load_frozen_ownership(RUN)
            self.assertEqual((len(routes), len(skipped)), (137, 12))
        finally:
            live.entries = original
        # 活聚合表随轮次增长，此处不断言其长度——冻结隔离的正确性只看冻结加载结果
        self.assertTrue(sys.modules['tools.atom_contract.destroy2.routes_67'] is live)


if __name__ == '__main__':
    unittest.main()
