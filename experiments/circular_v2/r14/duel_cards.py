"""Card definitions for the R14 independent-win-condition MiniDuel.

Rules are explicit toy rules; no strength score is attached to any card.
Starting hand is 3 cards for both players; the first player skips the
turn-1 draw (the second player draws at the start of their first turn).
Each turn allows at most one attack.  LP starts at 4000.
"""

DUEL_CARDS = {
    "res": {"kind": "monster", "atk": 1000, "normal": True},
    "big": {"kind": "monster", "atk": 3000, "normal": False,
            "special_from_hand": True},
    "gift": {"kind": "monster", "atk": 1500, "normal": True,
             "destroy_benefit": "ss_res_deck"},
    "gy_res": {"kind": "monster", "atk": 500, "normal": False,
               "gy_effect": "ss_res_deck"},
    "starter": {"kind": "spell", "spell": "starter", "negatable": True},
    "starter2": {"kind": "spell", "spell": "starter2", "negatable": True},
    "search_start": {"kind": "spell", "spell": "search_start", "negatable": True},
    "draw2": {"kind": "spell", "spell": "draw2", "negatable": True},
    "search_big": {"kind": "spell", "spell": "search_big", "negatable": True},
    "search_res": {"kind": "spell", "spell": "search_res", "negatable": True},
    "ss_res": {"kind": "spell", "spell": "ss_res", "negatable": True},
    "burn2": {"kind": "spell", "spell": "burn2", "negatable": True},
    "destroy": {"kind": "spell", "spell": "destroy", "negatable": True},
    "mill": {"kind": "spell", "spell": "mill", "negatable": True},
    "neg": {"kind": "trap", "response": "neg"},
    "altwin": {"kind": "spell", "spell": "altwin", "negatable": True},
    "brick": {"kind": "monster", "atk": 0, "normal": False},
    "blank": {"kind": "monster", "atk": 0, "normal": False},
}

ATK = {name: d.get("atk", 0) for name, d in DUEL_CARDS.items()}


def atk_of(name):
    return ATK.get(name, 0)


def is_monster(name):
    return DUEL_CARDS.get(name, {}).get("kind") == "monster"


def is_spell(name):
    return DUEL_CARDS.get(name, {}).get("kind") == "spell"
