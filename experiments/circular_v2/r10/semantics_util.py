"""Setcode-word filter fix and cross-module reference patching."""
import importlib
import sys

from ..r8 import filters as _filters

_ORIG_MATCH = _filters.card_matches_filter


def setcode_values(sc):
    sc = int(sc or 0)
    return {int((sc >> (16 * i)) & 0xFFFF) for i in range(4)} - {0}


def card_matches_filter(db, filt, exclude_code=None, actor_db=None, seq=None):
    if not filt:
        return _ORIG_MATCH(db, filt, exclude_code=exclude_code,
                           actor_db=actor_db, seq=seq)
    if filt.get("any_of"):
        return any(card_matches_filter(db, sub, exclude_code=exclude_code,
                                       actor_db=actor_db, seq=seq)
                   for sub in filt["any_of"])
    rest = dict(filt)
    setcards = rest.pop("setcards", None)
    if setcards:
        words = setcode_values((db or {}).get("setcode", 0))
        if not any(int(s) in words for s in setcards):
            return False
    return _ORIG_MATCH(db, rest, exclude_code=exclude_code,
                       actor_db=actor_db, seq=seq)


def _import_all(paths):
    for mod in paths:
        try:
            importlib.import_module(mod)
        except Exception:
            pass


PACKAGES = (
    "experiments.circular_v2.r8.actions",
    "experiments.circular_v2.r8.actions_effects",
    "experiments.circular_v2.r8.actions_extra",
    "experiments.circular_v2.r8.effect_support",
    "experiments.circular_v2.r8.state_util",
    "experiments.circular_v2.r8.material_combos",
    "experiments.circular_v2.r8.planner",
    "experiments.circular_v2.r8.filters",
    "experiments.circular_v2.r9.constraints",
)


def patch_references():
    _import_all(PACKAGES)
    for name, mod in list(sys.modules.items()):
        if not name.startswith("experiments.circular_v2."):
            continue
        if getattr(mod, "card_matches_filter", None) is _ORIG_MATCH:
            setattr(mod, "card_matches_filter", card_matches_filter)
    _filters.card_matches_filter = card_matches_filter
