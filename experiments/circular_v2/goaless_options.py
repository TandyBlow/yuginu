"""Mode defaults and action ordering for goal-less search."""
from .choice_filter import order_choices

DIRECTION_KEYS = ("hand_count", "field_monsters", "field_links", "szone_count",
                  "overlay_material_count", "normal_summon_available", "lp",
                  "distinct_cards_accessed", "opponent_hand_lost",
                  "opponent_field_lost", "negated_effects", "restriction_count")
NODE_FEATURE_KEYS = DIRECTION_KEYS + ("grave_count", "removed_count", "extra_count",
                                      "opponent_grave_gained", "normal_summon_used")

UNSELECT_ONLY = {"unselect": True, "position": False, "place": False}


def resolve_spec(spec, mode, symmetry_prune=None):
    out = dict(spec)
    if symmetry_prune is not None:
        out["symmetry_prune"] = symmetry_prune
    elif "symmetry_prune" not in out:
        out["symmetry_prune"] = False if mode == "conservative" else dict(UNSELECT_ONLY)
    return out


def make_order_fn(name):
    if name in (None, "default"):
        return None
    if name == "natural":
        return lambda legal: list(legal)
    if name == "reverse":
        return lambda legal: list(reversed(order_choices(legal)))
    if name == "label":
        return lambda legal: sorted(legal, key=lambda c: c["label"])
    raise ValueError(f"unknown action order: {name}")
