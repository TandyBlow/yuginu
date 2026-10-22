"""Ownership review table integrity for the round-three extension."""
import unittest
from ..destroy2.ownership import OWNERSHIP, SKIPPED
from ..destroy2.reviews116 import REVIEWS


class TestOwnership(unittest.TestCase):
    def test_table_shape(self):
        self.assertEqual(len(OWNERSHIP), 35)
        for cid, group in OWNERSHIP.items():
            self.assertIsInstance(cid, int)
            self.assertEqual(len(group), 2)
            row, effect = group
            self.assertIsInstance(row, int)
            self.assertIsInstance(effect, int)
            self.assertGreaterEqual(row, 0)
            self.assertGreaterEqual(effect, 1)

    def test_disjoint_from_round_two_tables(self):
        self.assertFalse(set(OWNERSHIP) & set(REVIEWS), '116-cohort cards must stay in REVIEWS only')
        self.assertFalse(set(OWNERSHIP) & set(SKIPPED))
        self.assertEqual(len(SKIPPED), 7)
        for reason in SKIPPED.values():
            self.assertTrue(reason.startswith(('parser_split', 'runtime_')), reason)


if __name__ == '__main__':
    unittest.main()
