"""Round-six table integrity: same-shape tranche continuation."""
import unittest
from ..destroy2.ownership import OWNERSHIP, OWNERSHIP_ROUTES, OWNERSHIP_ROUTE_META, SKIPPED
from ..destroy2.reviews116 import REVIEWS

# 本轮定稿：路由级表 103 条（五轮 71 + 本轮 32），卡级 35 不变，跳过 11
ROUND6_ROUTE_TOTAL = 103
ROUND6_SKIP_TOTAL = 11
ROUND6_NEW_ROUTE_CARDS = ['37818794', '38459905', '39853199', '42776855', '44052074', '44822037',
    '45533023', '47363932', '47766694', '48461764', '49181828', '51028231', '51497409', '51782995',
    '52711246', '55749927']


class TestRoundSixTable(unittest.TestCase):
    def test_table_shape(self):
        self.assertEqual(len(OWNERSHIP_ROUTES), ROUND6_ROUTE_TOTAL)
        self.assertEqual(set(OWNERSHIP_ROUTES), set(OWNERSHIP_ROUTE_META))
        self.assertEqual(len(OWNERSHIP), 35)

    def test_new_tranche_cards_each_have_two_routes(self):
        for cid in ROUND6_NEW_ROUTE_CARDS:
            routes = [k for k in OWNERSHIP_ROUTES if k[0] == int(cid)]
            self.assertEqual(len(routes), 2, cid)
            self.assertEqual(len({OWNERSHIP_ROUTES[k] for k in routes}), 2, f'{cid} two distinct groups')

    def test_skip_accounting(self):
        self.assertEqual(len(SKIPPED), ROUND6_SKIP_TOTAL)
        self.assertIn(38275183, SKIPPED)
        self.assertIn(39109382, SKIPPED)
        route_cards = {cid for cid, _ in OWNERSHIP_ROUTES}
        self.assertFalse(route_cards & set(SKIPPED))
        self.assertFalse(route_cards & set(REVIEWS))
        self.assertFalse(route_cards & set(OWNERSHIP))


if __name__ == '__main__':
    unittest.main()
