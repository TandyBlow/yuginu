"""Zone/op constants shared by composition modules."""

ZONE_FROM = {"search": "DECK", "to_hand": "DECK", "send_to_grave": "DECK",
             "summon_deck": "DECK", "revive": "GRAVE", "discard": "HAND",
             "discard_effect": "HAND", "summon_from_hand": "HAND",
             "summon_self": "HAND", "normal_summon": "HAND",
             "special_summon_other": "DECK", "destroy": "FIELD",
             "banish": "FIELD", "to_deck": "FIELD"}
ZONE_TO = {"search": "HAND", "to_hand": "HAND", "send_to_grave": "GRAVE",
           "summon_deck": "FIELD", "revive": "FIELD", "discard": "GRAVE",
           "discard_effect": "GRAVE", "summon_from_hand": "FIELD",
           "summon_self": "FIELD", "normal_summon": "FIELD",
           "special_summon_other": "FIELD", "destroy": "GRAVE",
           "banish": "REMOVED", "to_deck": "DECK"}
EXTRA_OPS = ("xyz_summon", "link_summon", "synchro_summon", "fusion_summon",
             "contact_fusion")
