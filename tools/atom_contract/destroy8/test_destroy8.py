"""Round-eight table integrity: same-shape tranche closure (残差归零)."""
import unittest
from ..destroy2.ownership import OWNERSHIP, OWNERSHIP_ROUTES, OWNERSHIP_ROUTE_META, SKIPPED
from ..destroy2.reviews116 import REVIEWS
from . import render

# 本轮定稿：路由级表 171 条（七轮 137 + 本轮 34），卡级 35 不变，跳过 13
ROUND8_ROUTE_TOTAL = 171
ROUND8_SKIP_TOTAL = 13
ROUND8_NEW_ROUTE_CARDS = ['75775867', '76895648', '78744660', '78783557', '82466274', '87468732',
    '88176533', '89477759', '89544521', '89824842', '90397998', '92359409', '92487128', '93130021',
    '95519486', '97417863', '98462037']


class TestRoundEightTable(unittest.TestCase):
    def test_table_shape(self):
        # 表随轮次增长；八轮定稿值 171 由当轮 verify 字面量钉，本测试锁八轮成员与下界
        self.assertGreaterEqual(len(OWNERSHIP_ROUTES), ROUND8_ROUTE_TOTAL)
        self.assertEqual(set(OWNERSHIP_ROUTES), set(OWNERSHIP_ROUTE_META))
        self.assertEqual(len(OWNERSHIP), 35)

    def test_new_tranche_cards_each_have_two_routes(self):
        for cid in ROUND8_NEW_ROUTE_CARDS:
            routes = [k for k in OWNERSHIP_ROUTES if k[0] == int(cid)]
            self.assertEqual(len(routes), 2, cid)
            self.assertEqual(len({OWNERSHIP_ROUTES[k] for k in routes}), 2, f'{cid} two distinct groups')

    def test_skip_accounting(self):
        self.assertGreaterEqual(len(SKIPPED), ROUND8_SKIP_TOTAL)
        self.assertIn(99940363, SKIPPED)
        route_cards = {cid for cid, _ in OWNERSHIP_ROUTES}
        self.assertFalse(route_cards & set(SKIPPED))
        self.assertFalse(route_cards & set(REVIEWS))
        self.assertFalse(route_cards & set(OWNERSHIP))

    def test_render_literals_match_tables(self):
        # 报告字面量与活表互锁：第八轮报告初稿曾整体沿用七轮正文未被察觉，此处锁死该偏差类
        self.assertEqual(render.ROUND8_NEW_ROUTES, 34)
        self.assertEqual(render.ROUND8_NEW_CARDS, 17)
        self.assertEqual(render.ROUND8_NEW_SKIPS, [99940363])
        self.assertEqual(set(render.SKIP_LABELS), {99940363})
        self.assertGreaterEqual(render.ROUND8_TOTAL_ROUTES, len(OWNERSHIP) + ROUND8_ROUTE_TOTAL)
        self.assertIn('第八轮', render.ROUND8_TITLE)
        self.assertIn('收官', render.ROUND8_TITLE)


if __name__ == '__main__':
    unittest.main()
