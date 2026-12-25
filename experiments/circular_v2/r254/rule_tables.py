"""Tables and clause helper for generic profile rules."""
ATTR_BITS = {"ATTRIBUTE_EARTH": 1, "ATTRIBUTE_WATER": 2,
             "ATTRIBUTE_FIRE": 4, "ATTRIBUTE_WIND": 8,
             "ATTRIBUTE_LIGHT": 16, "ATTRIBUTE_DARK": 32,
             "ATTRIBUTE_DIVINE": 64}

SUPPLY_OUTPUTS = {
    "search": ["search"], "summon": ["special_summon", "field_body"],
    "self_summon": ["extender", "field_body", "special_summon"],
    "revive": ["revive", "special_summon", "field_body"],
    "send_to_grave": ["grave_setup"], "draw": ["draw"],
    "destroy": ["removal"], "banish": ["removal"], "to_deck": ["recycle"],
    "to_hand": ["recycle"], "recover": ["recycle"], "recycle": ["recycle"],
    "tokens": ["field_body"], "lock": ["lock"], "protection": ["protection"],
    "burn": ["burn"], "equip": ["utility"], "discard_effect": ["utility"],
}

INTERACTION_TYPES = {
    "disable_effect": "negate", "negate": "negate", "disable": "negate",
    "discard": "hand_rip", "hand_rip": "hand_rip", "destroy": "removal",
    "banish": "removal", "protection": "protection", "burn": "burn",
    "damage": "burn", "remove": "removal",
}

UTILITY_TYPES = {
    "grant_effect": "utility", "trap_same_turn": "set_quick",
    "extra_normal_summon": "extra_normal", "overlay": "material",
    "lock": "lock",
}

CAP_OUTPUTS = {
    "negate": "negate", "destroy": "removal", "banish": "removal",
    "erase": "removal", "lock": "lock", "protection": "protection",
    "discard": "hand_rip", "burn": "burn", "recovery": "recycle",
    "to_hand": "recycle", "send_grave": "grave_setup",
    "extra_xyz_summon": "extra_summon",
}


def _clause(desc):
    d = desc or ""
    cut = len(d)
    for m in ("才能发动", "发动时", "的场合", "时可以发动"):
        i = d.find(m)
        if i != -1:
            cut = min(cut, i)
    return d[:cut]
