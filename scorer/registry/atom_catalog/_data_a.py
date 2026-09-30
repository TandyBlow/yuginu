"""_data_a — 由 atom_catalog.py 拆出"""


from ._spec import AtomSpec

_CATALOG_A: dict[str, AtomSpec] = {
    # ── 抽卡 / 检索 ──
    "DRAW_PURE":             AtomSpec("DRAW_PURE", 2.5, "draw", ["ON_DRAW"]),
    "DRAW_AND_REVEAL":       AtomSpec("DRAW_AND_REVEAL", 1.5, "draw", ["ON_DRAW"]),
    "DRAW_THEN_REVEAL":      AtomSpec("DRAW_THEN_REVEAL", 1.5, "draw", ["ON_DRAW"]),  # §3.2.1: 抽卡后展示
    "DRAW_THEN_DISCARD":     AtomSpec("DRAW_THEN_DISCARD", 1.2, "draw", ["ON_DRAW"]),
    "DRAW_THEN_RETURN":      AtomSpec("DRAW_THEN_RETURN", 0.8, "draw", ["ON_DRAW"]),  # §3.2.1: 抽卡后返回
    "DRAW_THEN_BANISH":      AtomSpec("DRAW_THEN_BANISH", 0.9, "draw", ["ON_DRAW"]),  # §3.2.1: 抽卡后除外
    "DRAW_UNTIL":            AtomSpec("DRAW_UNTIL", 1.2, "draw", ["ON_DRAW"]),
    "PER_TURN_DRAW":         AtomSpec("PER_TURN_DRAW", 2.5, "draw", ["ON_DRAW"]),
    "DRAW_PER_TURN":         AtomSpec("DRAW_PER_TURN", 2.5, "draw", ["ON_DRAW"]),    # §3.2.1: 每回合抽卡
    "TRIGGER_DRAW":          AtomSpec("TRIGGER_DRAW", 0.8, "draw", ["ON_DRAW"]),
    "OPPONENT_DRAW":         AtomSpec("OPPONENT_DRAW", -0.3, "draw", []),
    "BOTH_DRAW":             AtomSpec("BOTH_DRAW", 0.5, "draw", ["ON_DRAW"]),

    # P60-TI-ALIGN: 所有SEARCH原子产生ON_ADDED_TO_HAND事件（供TI匹配使用）
    "SEARCH_EXACT_NAME":     AtomSpec("SEARCH_EXACT_NAME", 1.5, "search", ["ON_ADDED_TO_HAND"]),
    "SEARCH_ARCHETYPE":      AtomSpec("SEARCH_ARCHETYPE", 1.8, "search", ["ON_ADDED_TO_HAND"]),
    "SEARCH_RACE":           AtomSpec("SEARCH_RACE", 1.3, "search", ["ON_ADDED_TO_HAND"]),
    "SEARCH_ATTRIBUTE":      AtomSpec("SEARCH_ATTRIBUTE", 1.3, "search", ["ON_ADDED_TO_HAND"]),
    "SEARCH_LEVEL":          AtomSpec("SEARCH_LEVEL", 1.2, "search", ["ON_ADDED_TO_HAND"]),
    "SEARCH_ATK_DEF":        AtomSpec("SEARCH_ATK_DEF", 1.0, "search", ["ON_ADDED_TO_HAND"]),
    "SEARCH_ANY_MONSTER":    AtomSpec("SEARCH_ANY_MONSTER", 1.5, "search", ["ON_ADDED_TO_HAND"]),
    "SEARCH_BY_MONSTER_CARD_TYPE": AtomSpec("SEARCH_BY_MONSTER_CARD_TYPE", 1.55, "search", ["ON_ADDED_TO_HAND"]),
    "SEARCH_ANY_CARD":       AtomSpec("SEARCH_ANY_CARD", 1.6, "search", ["ON_ADDED_TO_HAND"]),
    "SEARCH_MULTI":          AtomSpec("SEARCH_MULTI", 1.6, "search", ["ON_ADDED_TO_HAND"]),
    "SELECT_ADD_TO_HAND":    AtomSpec("SELECT_ADD_TO_HAND", 1.0, "search", ["ON_ADDED_TO_HAND"]),
    "SEARCH_TO_EXTRA_DECK": AtomSpec("SEARCH_TO_EXTRA_DECK", 1.2, "search", []),

    # ── 堆墓 ──
    "MILL_DECK_EXACT":       AtomSpec("MILL_DECK_EXACT", 1.5, "mill", ["ON_SENT_TO_GY"]),
    "MILL_DECK_RANGE":       AtomSpec("MILL_DECK_RANGE", 1.2, "mill", ["ON_SENT_TO_GY"]),
    "MILL_DECK_TOP":         AtomSpec("MILL_DECK_TOP", 0.6, "mill", ["ON_SENT_TO_GY"]),
    "MILL_HAND":             AtomSpec("MILL_HAND", 0.3, "mill", ["ON_SENT_TO_GY", "ON_DISCARD"]),
    "MILL_OPPONENT_DECK":    AtomSpec("MILL_OPPONENT_DECK", 1.8, "mill", ["ON_SENT_TO_GY"]),

    # ── 回收 ──
    "RECOVER_TO_HAND":       AtomSpec("RECOVER_TO_HAND", 1.5, "recovery", []),
    "RECOVER_TO_FIELD":      AtomSpec("RECOVER_TO_FIELD", 2.0, "recovery", []),
    "RECOVER_TO_DECK":       AtomSpec("RECOVER_TO_DECK", 0.8, "recovery", []),
    "RECOVER_TO_EXTRA":      AtomSpec("RECOVER_TO_EXTRA", 1.0, "recovery", []),
    "RECOVER_BANISH_TO_GY":  AtomSpec("RECOVER_BANISH_TO_GY", 1.2, "recovery", []),
    "RETURN_TO_EXTRA_DECK":  AtomSpec("RETURN_TO_EXTRA_DECK", 1.5, "recovery", []),

    # ── 特殊召唤 ──
    "SS_FROM_DECK":          AtomSpec("SS_FROM_DECK", 2.5, "summon", ["ON_SPECIAL_SUMMON"]),
    "SS_FROM_GY":            AtomSpec("SS_FROM_GY", 2.0, "summon", ["ON_SPECIAL_SUMMON"]),
    "SS_FROM_BANISH":        AtomSpec("SS_FROM_BANISH", 1.8, "summon", ["ON_SPECIAL_SUMMON"]),
    "SS_FROM_HAND":          AtomSpec("SS_FROM_HAND", 1.0, "summon", ["ON_SPECIAL_SUMMON"]),
    "SS_FROM_EXTRA_DECK":    AtomSpec("SS_FROM_EXTRA_DECK", 2.2, "summon", ["ON_SPECIAL_SUMMON"]),
    "SS_UNSPECIFIED":        AtomSpec("SS_UNSPECIFIED", 1.0, "summon", ["ON_SPECIAL_SUMMON"]),
    "SS_SELF_FROM_HAND":     AtomSpec("SS_SELF_FROM_HAND", 0.8, "summon", ["ON_SPECIAL_SUMMON"]),
    "SS_SELF_FROM_GY":       AtomSpec("SS_SELF_FROM_GY", 1.5, "summon", ["ON_SPECIAL_SUMMON"]),
    "SS_SELF_FROM_HAND_GY":  AtomSpec("SS_SELF_FROM_HAND_GY", 1.22, "summon", ["ON_SPECIAL_SUMMON"]),
    "SS_SELF_FROM_BANISH":   AtomSpec("SS_SELF_FROM_BANISH", 1.8, "summon", ["ON_SPECIAL_SUMMON"]),
    "SS_SELF_FROM_PENDULUM_ZONE": AtomSpec("SS_SELF_FROM_PENDULUM_ZONE", 1.1, "summon", ["ON_SPECIAL_SUMMON"]),
    "SS_TOKEN":              AtomSpec("SS_TOKEN", 1.3, "summon", ["ON_SPECIAL_SUMMON"]),
    "FUSION_SUMMON":         AtomSpec("FUSION_SUMMON", 1.8, "summon", ["ON_FUSION_SUMMON", "ON_SPECIAL_SUMMON"]),
    "SYNCHRO_SUMMON":        AtomSpec("SYNCHRO_SUMMON", 1.8, "summon", ["ON_SYNCHRO_SUMMON", "ON_SPECIAL_SUMMON"]),
    "XYZ_SUMMON":            AtomSpec("XYZ_SUMMON", 2.0, "summon", ["ON_XYZ_SUMMON", "ON_SPECIAL_SUMMON"]),
    "LINK_SUMMON":           AtomSpec("LINK_SUMMON", 1.8, "summon", ["ON_LINK_SUMMON", "ON_SPECIAL_SUMMON"]),
    "PENDULUM_SUMMON":        AtomSpec("PENDULUM_SUMMON", 1.5, "summon", ["ON_SPECIAL_SUMMON"]),
    "SS_RITUAL_FROM_HAND":   AtomSpec("SS_RITUAL_FROM_HAND", 1.8, "summon", ["ON_RITUAL_SUMMON", "ON_SPECIAL_SUMMON"]),
    "SS_RITUAL_FROM_HAND_NO_SPELL": AtomSpec("SS_RITUAL_FROM_HAND_NO_SPELL", 2.0, "summon", ["ON_RITUAL_SUMMON"]),
    "SS_RITUAL_FROM_DECK":   AtomSpec("SS_RITUAL_FROM_DECK", 2.2, "summon", ["ON_RITUAL_SUMMON", "ON_SPECIAL_SUMMON"]),
    "PLACE_FROM_DECK":       AtomSpec("PLACE_FROM_DECK", 2.2, "summon", ["ON_SPECIAL_SUMMON"]),
    "PLACE_FROM_GY":         AtomSpec("PLACE_FROM_GY", 2.0, "summon", ["ON_SPECIAL_SUMMON"]),
    "PLACE_FROM_HAND":       AtomSpec("PLACE_FROM_HAND", 1.5, "summon", ["ON_SPECIAL_SUMMON"]),
    "PLACE_FROM_DECK_GY":    AtomSpec("PLACE_FROM_DECK_GY", 2.0, "summon", ["ON_SPECIAL_SUMMON"]),
    "PLACE_FROM_HAND_DECK_GY": AtomSpec("PLACE_FROM_HAND_DECK_GY", 1.9, "summon", ["ON_SPECIAL_SUMMON"]),
    "PLACE_ON_DECK_TOP":    AtomSpec("PLACE_ON_DECK_TOP", 1.2, "misc", []),
    "PLACE_IN_PENDULUM_ZONE": AtomSpec("PLACE_IN_PENDULUM_ZONE", 2.0, "misc", []),
}
