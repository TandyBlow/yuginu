"""R10 exact hand-loss models: known answers, mode ordering, grave model."""
import unittest

from experiments.circular_v2.r10 import discard


def _pct(res, k, mode):
    return res["by_k"][f"k{k}"][mode]["percent"]


class TestR10Discard(unittest.TestCase):
    def test_one_starter_four_dead_known_answers(self):
        deck = {1: 1, 2: 4}
        routes = [{"hand_min": {1: 1}, "deck_min": {}, "generic": []}]
        res = discard.evaluate(deck, routes, ks=(1, 2))
        self.assertEqual(res["s0_normal_opening"]["percent"], 100.0)
        self.assertAlmostEqual(_pct(res, 1, "active"), 100.0, places=4)
        self.assertAlmostEqual(_pct(res, 1, "random"), 80.0, places=4)
        self.assertAlmostEqual(_pct(res, 1, "adversarial"), 0.0, places=4)
        self.assertAlmostEqual(_pct(res, 2, "random"), 60.0, places=4)
        self.assertAlmostEqual(_pct(res, 2, "active"), 100.0, places=4)
        self.assertAlmostEqual(_pct(res, 2, "adversarial"), 0.0, places=4)
        for k in (1, 2):
            self.assertGreaterEqual(_pct(res, k, "active"),
                                    _pct(res, k, "random"))
            self.assertGreaterEqual(_pct(res, k, "random"),
                                    _pct(res, k, "adversarial"))

    def test_two_replaceable_starters_known_answers(self):
        deck = {1: 1, 2: 1, 3: 3}
        routes = [{"hand_min": {1: 1}, "deck_min": {}, "generic": []},
                  {"hand_min": {2: 1}, "deck_min": {}, "generic": []}]
        res = discard.evaluate(deck, routes, ks=(1, 2, 3))
        self.assertAlmostEqual(_pct(res, 1, "active"), 100.0, places=4)
        self.assertAlmostEqual(_pct(res, 1, "random"), 100.0, places=4)
        self.assertAlmostEqual(_pct(res, 1, "adversarial"), 100.0, places=4)
        self.assertAlmostEqual(_pct(res, 2, "active"), 100.0, places=4)
        self.assertAlmostEqual(_pct(res, 2, "random"), 90.0, places=4)
        self.assertAlmostEqual(_pct(res, 2, "adversarial"), 0.0, places=4)
        self.assertAlmostEqual(_pct(res, 3, "random"), 70.0, places=4)
        self.assertAlmostEqual(_pct(res, 3, "adversarial"), 0.0, places=4)
        for k in (1, 2, 3):
            self.assertGreaterEqual(_pct(res, k, "active"),
                                    _pct(res, k, "random"))
            self.assertGreaterEqual(_pct(res, k, "random"),
                                    _pct(res, k, "adversarial"))

    def test_random_discard_exact_fraction(self):
        deck = {1: 1, 2: 4}
        routes = [{"hand_min": {1: 1}, "deck_min": {}, "generic": []}]
        num, den = discard.hand_loss({1: 1, -1: 4}, routes, {2: 4}, 1,
                                     "random")
        self.assertEqual((num, den), (4, 5))
        num2, den2 = discard.hand_loss({1: 1, -1: 4}, routes, {2: 4}, 2,
                                       "random")
        self.assertEqual((num2, den2), (6, 10))

    def test_discarded_card_moves_to_grave_not_deck(self):
        # Route needs card 1 in deck; if it was in hand and discarded it
        # cannot satisfy deck_min.
        deck = {1: 1, 9: 4}
        route = {"hand_min": {}, "deck_min": {1: 1}, "generic": []}
        res = discard.evaluate(deck, [route], ks=(1,))
        self.assertAlmostEqual(res["s0_normal_opening"]["percent"], 0.0)
        self.assertAlmostEqual(_pct(res, 1, "active"), 0.0)

    def test_grave_resource_model(self):
        route = {"hand_min": {}, "deck_min": {}, "generic": [],
                 "grave_min": {1: 1}}
        hand = {1: 1, -1: 4}
        ok, den = discard.hand_loss(hand, [route], {2: 4}, 1, "active")
        self.assertEqual((ok, den), (1, 1))
        res = discard.evaluate({1: 1, 2: 4}, [route], ks=(1,))
        self.assertEqual(res["s0_normal_opening"]["percent"], 0.0)
        self.assertAlmostEqual(_pct(res, 1, "active"), 100.0)
        self.assertAlmostEqual(_pct(res, 1, "random"), 20.0)


if __name__ == "__main__":
    unittest.main()
