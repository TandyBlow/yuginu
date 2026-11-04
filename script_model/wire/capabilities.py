"""Candidate families and their source APIs; an API may have multiple candidate views."""

FAMILY_METHOD = {
    "LP_RECOVER": "Recover", "DESTROY": "Destroy", "SEARCH": "SendtoHand",
    "DRAW": "Draw", "LP_DAMAGE": "Damage", "SEND_TO_GY": "SendtoGrave",
    "BANISH": "Remove", "SEND_TO_HAND": "SendtoHand", "SEND_TO_DECK": "SendtoDeck",
    "SPECIAL_SUMMON": "SpecialSummon", "SPECIAL_SUMMON_STEP": "SpecialSummonStep",
    "SPECIAL_SUMMON_COMPLETE": "SpecialSummonComplete",
}
WIRED_TYPES = tuple(FAMILY_METHOD)
WIRED_METHODS = tuple(dict.fromkeys(FAMILY_METHOD.values()))
METHOD_FAMILIES = {method: tuple(family for family, api in FAMILY_METHOD.items()
                                 if api == method) for method in WIRED_METHODS}
