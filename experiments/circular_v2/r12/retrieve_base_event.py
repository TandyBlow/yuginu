"""Base game-rule options for events and card-existence goals."""
from .retrieve_base_helpers import (abs_role, goal_key, _m, _BATTLE_EVENTS,
                                    _BASE_PREDICATE_KINDS)
from . import v2_filters as F


def base_event_options(goal, side):
    k = goal.get("kind")

    if k in ("event", "event_any"):
        evs = [goal.get("event")] if k == "event" else goal.get("events") or []
        opts = []
        for ev in evs:
            if not isinstance(ev, str):
                continue
            if ev == "EVENT_FREE_CHAIN":
                opts.append(("base", _m("free_chain_window")))
            elif ev in ("EVENT_CHAINING", "EVENT_CHAIN_ACTIVATING"):
                opts.append(("base", _m("any_activation_creates_chain")))
            elif ev in ("EVENT_SUMMON", "EVENT_SUMMON_SUCCESS", "EVENT_MSET"):
                m = _m("normal_summon_window", normal_summons=1)
                if abs_role(goal.get("actor"), side) == "opponent":
                    m.update(opponent_action=True, opponent_choice=True)
                opts.append(("base", m))
            elif ev in ("EVENT_SPSUMMON", "EVENT_SPSUMMON_SUCCESS",
                        "EVENT_SPSUMMON_SUCCESS_G_P"):
                m = _m("any_special_summon_window", special_summons=1)
                if abs_role(goal.get("actor"), side) == "opponent":
                    m.update(opponent_action=True, opponent_choice=True)
                opts.append(("base", m))
            elif ev in _BATTLE_EVENTS:
                opts.append(("base", _m("battle_can_occur")))
            elif ev in ("EVENT_BE_MATERIAL", "EVENT_BE_PRE_MATERIAL"):
                opts.append(("base", _m("material_use_window",
                                        notes=["assumes 2 materials available"])))
            elif ev == "EVENT_DRAW":
                opts.append(("base", _m("normal_draw_step", turns=2)))
            elif ev == "EVENT_TURN_END":
                opts.append(("base", _m("turn_end", turns=2)))
            elif ev in ("EVENT_DESTROY", "EVENT_DESTROYED") and side == "self":
                opts.append(("base", _m("battle_destroy_window",
                                        notes=["battle destroy assumed possible"])))
        if opts:
            return [{"status": "base", "goal_key": goal_key(goal),
                     "assumption": a, "metrics": m, "depth": 0}
                    for a, m in opts]
        return None
    if k == "exists_card":
        owner = abs_role(goal.get("owner"), side)
        locs = [str(x).replace("LOCATION_", "") for x in
                goal.get("locations") or []]
        if goal.get("negated"):
            return [{"status": "constraint", "goal_key": goal_key(goal),
                     "assumption": "must_not_exist", "metrics": _m(
                         "negative_existence_unverified",
                         unresolved=["negated_exists_unverified"]),
                     "depth": 0}]
        if goal.get("filter") and not F.filter_is_empty(goal.get("filter")):
            if goal.get("self_card") and owner == side:
                return None
            return None
        if owner == side:
            if set(locs) & {"HAND", "DECK"}:
                return [{"status": "base", "goal_key": goal_key(goal),
                         "assumption": "any_card_in_%s" % ",".join(locs),
                         "metrics": _m("any_card_in_own_" + "_".join(locs)),
                         "depth": 0}]
            if set(locs) & {"MZONE", "SZONE", "ONFIELD", "FZONE"}:
                return [{"status": "base", "goal_key": goal_key(goal),
                         "assumption": "own_field_card_available",
                         "metrics": _m("any_card_on_own_field",
                                       normal_summons=1),
                         "depth": 0}]
        else:
            opts = []
            if "HAND" in locs:
                opts.append({"status": "base", "goal_key": goal_key(goal),
                             "assumption": "opponent_initial_hand_nonempty",
                             "metrics": _m("opponent_initial_hand",
                                           opponent_any_resource=True),
                             "depth": 0})
            if set(locs) & {"MZONE", "SZONE", "ONFIELD"}:
                opts.append({"status": "base", "goal_key": goal_key(goal),
                             "assumption": "opponent_field_card_available",
                             "metrics": _m("opponent_field_card",
                                           opponent_action=True,
                                           opponent_choice=True,
                                           opponent_any_resource=True,
                                           requires_opponent_field=True),
                             "depth": 0})
            return opts or None
