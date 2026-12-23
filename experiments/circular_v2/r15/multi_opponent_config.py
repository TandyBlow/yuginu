"""Shared configuration for R15 multi-opponent experiment."""
POOL_L = ("starter", "big", "res", "burn2", "neg", "pair_a", "pair_b")
DECK_SIZE, CAP = 6, 3
HAND_SIZE, HORIZON, LP = 3, 2, 2000
OPPONENTS = {
    "fast_attack": {"res": 2, "burn2": 2, "big": 1, "starter": 1},
    "resource_grind": {"res": 2, "draw2": 2, "neg": 1, "big": 1},
    "heavy_interference": {"neg": 2, "destroy": 1, "bounce": 1,
                            "banish": 1, "res": 1},
    "combo": {"starter": 2, "pair_a": 1, "pair_b": 1, "big": 2},
    "altwin": {"altwin": 2, "starter": 1, "big": 1, "res": 1, "neg": 1},
    "defensive_stall": {"neg": 2, "bounce": 1, "destroy": 1,
                        "lock_draw": 1, "res": 1},
}
HOLDOUT = "heavy_interference"
TOL = 1e-9
