"""Per-route ownership table integrity for the round-four extension."""
import unittest
from ..destroy2.ownership import OWNERSHIP, OWNERSHIP_ROUTES, SKIPPED
from ..destroy2.reviews116 import REVIEWS


class TestOwnershipRoutes(unittest.TestCase):
    def test_table_shape(self):
        self.assertEqual(len(OWNERSHIP_ROUTES), 39)
        self.assertEqual(len(set(OWNERSHIP_ROUTES)), 39)
        for (cid, span), group in OWNERSHIP_ROUTES.items():
            self.assertIsInstance(cid, int)
            self.assertIsInstance(span, int)
            self.assertGreater(span, 0)
            row, effect = group
            self.assertIsInstance(row, int)
            self.assertIsInstance(effect, int)

    def test_disjoint_from_other_tables(self):
        route_cards = {cid for cid, _ in OWNERSHIP_ROUTES}
        self.assertFalse(route_cards & set(OWNERSHIP), 'card-level and route-level tables stay disjoint')
        self.assertFalse(route_cards & set(REVIEWS))
        self.assertFalse(route_cards & set(SKIPPED))
        self.assertFalse(set(OWNERSHIP) & set(SKIPPED))
        self.assertEqual(len(SKIPPED), 9)


if __name__ == '__main__':
    unittest.main()
