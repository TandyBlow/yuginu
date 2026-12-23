"""R15 extended MiniDuel card definitions. No strength/score fields exist."""

# kind: monster/spell/trap; spell names keyed by card name (spell == name).
# R14 card semantics are preserved exactly for the 14-deck regression.
REF_CARDS = {
    "res": {"kind": "monster", "atk": 1000, "normal": True},
    "res2": {"kind": "monster", "atk": 1000, "normal": True},
    "big": {"kind": "monster", "atk": 3000, "normal": False,
            "special_from_hand": True},
    "gift": {"kind": "monster", "atk": 1500, "normal": True,
             "destroy_benefit": "ss_res_deck"},
    "gy_res": {"kind": "monster", "atk": 500, "normal": False,
               "gy_effect": "ss_res_deck"},
    "starter": {"kind": "spell", "spell": "starter", "negatable": True},
    "starter2": {"kind": "spell", "spell": "starter2", "negatable": True},
    "search_start": {"kind": "spell", "spell": "search_start",
                     "negatable": True},
    "draw2": {"kind": "spell", "spell": "draw2", "negatable": True},
    "search_big": {"kind": "spell", "spell": "search_big",
                   "negatable": True},
    "search_res": {"kind": "spell", "spell": "search_res",
                   "negatable": True},
    "ss_res": {"kind": "spell", "spell": "ss_res", "negatable": True},
    "burn2": {"kind": "spell", "spell": "burn2", "negatable": True},
    "destroy": {"kind": "spell", "spell": "destroy", "negatable": True},
    "mill": {"kind": "spell", "spell": "mill", "negatable": True},
    "neg": {"kind": "trap", "response": "neg"},
    "altwin": {"kind": "spell", "spell": "altwin", "negatable": True},
    "brick": {"kind": "monster", "atk": 0, "normal": False},
    "blank": {"kind": "monster", "atk": 0, "normal": False},
    # --- R15 extensions ---
    "banish": {"kind": "spell", "spell": "banish", "negatable": True},
    "bounce": {"kind": "spell", "spell": "bounce", "negatable": True},
    "revive_big": {"kind": "spell", "spell": "revive_big",
                   "negatable": True},
    "future_ss": {"kind": "spell", "spell": "future_ss",
                  "negatable": True},
    "lock_draw": {"kind": "spell", "spell": "lock_draw",
                  "negatable": True},
    "hopt_burn": {"kind": "spell", "spell": "hopt_burn", "negatable": True,
                  "hopt": True},
    "pair_a": {"kind": "spell", "spell": "pair_a", "negatable": True},
    "pair_b": {"kind": "monster", "atk": 400, "normal": True},
    "catalyst": {"kind": "monster", "atk": 0, "normal": True},
    "reactor": {"kind": "spell", "spell": "reactor", "negatable": True},
    "target": {"kind": "spell", "spell": "target", "negatable": True},
    "core_a": {"kind": "monster", "atk": 1200, "normal": True},
    "core_b": {"kind": "monster", "atk": 1200, "normal": True},
    "core_search": {"kind": "spell", "spell": "core_search",
                    "negatable": True},
    "core_ss": {"kind": "spell", "spell": "core_ss", "negatable": True},
    "double_burn": {"kind": "spell", "spell": "double_burn",
                    "negatable": True},
    "syn_a": {"kind": "spell", "spell": "syn_a", "negatable": True},
    "syn_b": {"kind": "monster", "atk": 0, "normal": True},
    "syn_c": {"kind": "spell", "spell": "syn_c", "negatable": True},
}

ATK = {name: d.get("atk", 0) for name, d in REF_CARDS.items()}

# Card names whose presence/identity is observable from GY by card rules.
GY_OBSERVABLE = frozenset({"gy_res", "big"})  # big read by revive_big
BANISH_OBSERVABLE = frozenset()


def atk_of(name):
    return ATK.get(name, 0)


def is_monster(name):
    return REF_CARDS.get(name, {}).get("kind") == "monster"


def is_spell(name):
    return REF_CARDS.get(name, {}).get("kind") == "spell"
