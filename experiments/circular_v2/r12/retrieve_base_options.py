"""Dispatcher for base game-rule options."""
from .retrieve_base_event import base_event_options
from .retrieve_base_loc import base_location_options


def base_options(goal, side, owner_card, meta_of, supplied_by_us=False):
    """Game-rule base options for a goal (None if none applicable)."""
    if goal.get("kind") in ("event", "event_any", "exists_card"):
        return base_event_options(goal, side)
    return base_location_options(goal, side, owner_card, meta_of,
                                 supplied_by_us=supplied_by_us)
