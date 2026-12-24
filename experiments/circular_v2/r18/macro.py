"""Macro-action levels and interruption policy for hierarchical search."""
from . import ordering as O

MEANINGFUL = {
    "SELECT_IDLECMD", "SELECT_BATTLECMD", "SELECT_CHAIN", "SELECT_YESNO",
    "SELECT_EFFECTYN", "SELECT_OPTION", "SELECT_SUM", "SELECT_CARD",
    "SELECT_TRIBUTE", "SELECT_RELEASE",
}
TACTICAL_SKIP = {
    "SELECT_PLACE", "SELECT_DISFIELD", "SELECT_POSITION",
    "SELECT_UNSELECT_CARD", "SELECT_ATTACK_TARGET",
}
LEVELS = ("prompt_level", "deterministic_skip", "tactical_action",
          "plan_guided")


def is_meaningful(prompt, legal, level):
    name = prompt.get("name", "")
    if len(legal) <= 1:
        return False
    if level in ("prompt_level", "deterministic_skip"):
        return True
    if level == "tactical_action":
        return name in MEANINGFUL
    if level == "plan_guided":
        return name in MEANINGFUL
    return True


def tactical_pick(prompt, legal, obs, player, ctx=None):
    """Default micro-action inside a macro (no search branching)."""
    ordered = O.order_choices(prompt, legal, obs, player, ctx)
    return ordered[0] if ordered else legal[0]


def macro_decision(prompt, legal, obs, player, ctx):
    level = getattr(ctx, "macro_level", "prompt_level")
    if level == "prompt_level" or is_meaningful(prompt, legal, level):
        return None, "meaningful"
    return tactical_pick(prompt, legal, obs, player, ctx), f"macro:{level}"
