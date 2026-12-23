"""Deck suite and reference decks for MiniDuel experiments."""

OPPONENT_DECK = {"res": 2, "big": 1, "burn2": 1, "neg": 1, "starter": 1}

REFERENCE_DECK = {"starter": 1, "big": 1, "res": 2, "blank": 2}

CANDIDATE_DECKS = {
    "lethal_starter": {"starter": 2, "big": 1, "burn2": 1, "res": 1,
                       "blank": 1},
    "lethal_res": {"res": 2, "big": 2, "burn2": 1, "blank": 1},
    "burn_control": {"burn2": 2, "destroy": 1, "res": 1, "big": 1,
                     "blank": 1},
    "draw_engine": {"draw2": 2, "search_big": 1, "res": 1, "big": 1,
                    "blank": 1},
    "search_engine": {"search_start": 2, "starter": 2, "big": 1,
                      "blank": 1},
    "fragile_spells": {"starter": 3, "big": 1, "draw2": 1, "blank": 1},
    "spell_high": {"starter": 3, "big": 2, "blank": 1},
    "resilient_bodies": {"res": 3, "big": 2, "blank": 1},
    "body_mid": {"res": 2, "big": 2, "neg": 1, "blank": 1},
    "neg_guard": {"res": 2, "big": 1, "neg": 1, "starter": 1, "blank": 1},
    "altwin_combo": {"res": 2, "ss_res": 1, "altwin": 1, "starter": 1,
                     "big": 1},
    "gy_mill": {"mill": 1, "gy_res": 1, "res": 2, "big": 1, "starter": 1},
    "slow_control": {"destroy": 1, "burn2": 1, "neg": 1, "res": 2,
                     "big": 1},
    "brick_heavy": {"res": 2, "big": 1, "blank": 3},
}
