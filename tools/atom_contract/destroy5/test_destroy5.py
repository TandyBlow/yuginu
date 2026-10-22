"""Round-five table integrity: same-shape tranche bindings and skip accounting."""
import json
import unittest
from ..destroy2.ownership import OWNERSHIP, OWNERSHIP_ROUTES, OWNERSHIP_ROUTE_META, SKIPPED
from ..destroy2.reviews116 import REVIEWS

# 本轮定稿：路由级表 71 条（四轮 39 + 3493058 改判 2 + 同形批 30），卡级 35 不变
ROUND5_ROUTE_TOTAL = 71
ROUND5_SKIP_TOTAL = 9
ROUND5_NEW_ROUTE_CARDS = ['17760003', '18621798', '19025379', '19688343', '22866836', '23213239',
    '24070330', '24487411', '24878656', '25857977', '27782503', '28265983', '28423537', '32442017',
    '37491810']


class TestRoundFiveTable(unittest.TestCase):
    def test_table_shape(self):
        # 表随轮次增长；五轮定稿值 71 由当轮 verify 字面量钉，本测试锁五轮成员与下界
        self.assertGreaterEqual(len(OWNERSHIP_ROUTES), ROUND5_ROUTE_TOTAL)
        self.assertEqual(set(OWNERSHIP_ROUTES), set(OWNERSHIP_ROUTE_META))
        self.assertEqual(len(OWNERSHIP), 35)

    def test_new_tranche_cards_each_have_two_routes(self):
        for cid in ROUND5_NEW_ROUTE_CARDS:
            routes = [k for k in OWNERSHIP_ROUTES if k[0] == int(cid)]
            self.assertEqual(len(routes), 2, cid)
            groups = {OWNERSHIP_ROUTES[k] for k in routes}
            self.assertEqual(len(groups), 2, f'{cid} two routes must bind distinct groups')

    def test_same_span_pair_bound_distinctly(self):
        # 反绑负例：逐条锁 fact→组→AST 路径（verify 的 META↔账本对照会拦下任何交换）
        # 19688343 锚强于调用序：.0=Destroy(tc)（tc 溯到己方怪兽选择）、.1=Destroy(eg)（短路守卫内）
        self.assertEqual(OWNERSHIP_ROUTES[(19688343, 'D19688343.0')], (1, 2))
        self.assertEqual(OWNERSHIP_ROUTES[(19688343, 'D19688343.1')], (1, 1))
        self.assertTrue(OWNERSHIP_ROUTE_META[(19688343, 'D19688343.0')][2].endswith('cond.lhs.lhs.lhs.lhs'))
        self.assertTrue(OWNERSHIP_ROUTE_META[(19688343, 'D19688343.1')][2].endswith('cond.rhs.lhs'))
        for key in OWNERSHIP_ROUTE_META:
            self.assertEqual(len(OWNERSHIP_ROUTE_META[key]), 3)

    def test_group_value_swap_detected_on_non_special_card(self):
        # 非特例交换负例：19025379（两函数各一 Destroy）组值互换 → 组值断言必报；
        # 全表一致 → 空列表。verify5 对全部 71 键调用同一函数。
        from ..destroy2.closed_set import group_mismatches
        rows = {k: {'text_groups': json.dumps([list(g)])} for k, g in OWNERSHIP_ROUTES.items()}
        self.assertEqual(group_mismatches(rows, OWNERSHIP_ROUTES), [])
        rows[(19025379, 'D19025379.0')]['text_groups'] = '[[1,2]]'  # 表值 (1,1)
        rows[(19025379, 'D19025379.1')]['text_groups'] = '[[1,1]]'  # 表值 (1,2)
        bad = group_mismatches(rows, OWNERSHIP_ROUTES)
        self.assertEqual({k for k, _ in bad}, {(19025379, 'D19025379.0'), (19025379, 'D19025379.1')})

    def test_skip_accounting(self):
        self.assertGreaterEqual(len(SKIPPED), ROUND5_SKIP_TOTAL)
        self.assertIn(30118200, SKIPPED)
        route_cards = {cid for cid, _ in OWNERSHIP_ROUTES}
        self.assertFalse(route_cards & set(SKIPPED))
        self.assertFalse(route_cards & set(REVIEWS))
        self.assertFalse(route_cards & set(OWNERSHIP))


if __name__ == '__main__':
    unittest.main()
