"""Shared predicates and constants for capability accounting."""
from experiments.circular_v2.r23 import demands as DM

from . import patches

EFFECTIVE_SUPPLY = {
    "self_summon", "summon", "search", "to_hand", "send_to_grave",
    "tokens", "destroy", "banish", "steal", "equip", "place_field",
    "set", "discard_effect", "release", "to_deck",
}
TERMINAL_SUPPLY = {
    "interaction", "destroy", "banish", "steal", "discard_effect",
    "to_deck", "trap_same_turn", "level_change",
}
ZONES_FIELD = ("mzone", "emz", "szone", "fzone")


def _sem(cid):
    return patches._semantics(cid)


def _usable_effect(state, eff, inst):
    if not DM.conditions_ok(state, eff):
        return False
    if not DM.demands_feasible(state, eff, inst):
        return False
    return DM.supplies_feasible(state, eff, inst)


def _has_kind(eff, kinds):
    return any(s.get("kind") in kinds for s in eff.get("supplies") or ())
