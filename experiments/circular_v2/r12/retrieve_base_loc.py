"""Base game-rule options for location, readiness, cost and predicate goals."""
from .retrieve_base_helpers import (abs_role, goal_key, _m, is_monster,
                                    is_spell, is_trap, is_extra,
                                    tribute_need, _BASE_PREDICATE_KINDS)


def base_location_options(goal, side, owner_card, meta_of,
                          supplied_by_us=False):
    k = goal.get("kind")
    if k == "self_location":
        if side == "opponent" and supplied_by_us:
            return None
        meta = meta_of(owner_card) if owner_card else {}
        locs = [str(x).replace("LOCATION_", "") for x in
                goal.get("locations") or []]
        opts = []
        if "HAND" in locs:
            if side == "opponent":
                m = _m("card_in_hand")
                if supplied_by_us:
                    m["notes"].append("card supplied to opponent hand")
                else:
                    m.update(opponent_deck_dep=True,
                             opponent_specific_resource=True)
            else:
                m = _m("card_in_hand",
                       hand_cards=[owner_card] if owner_card else [])
            opts.append({"status": "base", "goal_key": goal_key(goal),
                         "assumption": "in_hand", "metrics": m, "depth": 0})
        if "MZONE" in locs and is_monster(meta) and not is_extra(meta):
            if side == "opponent":
                m = _m("opponent_card_on_field")
                if supplied_by_us:
                    m["notes"].append("card supplied to opponent field")
                else:
                    m.update(opponent_action=True, opponent_choice=True,
                             opponent_deck_dep=True,
                             opponent_specific_resource=True,
                             requires_opponent_field=True)
                    if tribute_need(meta):
                        m["notes"].append(
                            "opponent needs %d tribute(s)" % tribute_need(meta))
            else:
                m = _m("normal_summon", hand_cards=[owner_card],
                       normal_summons=1, tributes=tribute_need(meta))
                if tribute_need(meta):
                    m["notes"].append(
                        "needs %d tribute(s)" % tribute_need(meta))
            opts.append({"status": "base", "goal_key": goal_key(goal),
                         "assumption": "normal_summon", "metrics": m,
                         "depth": 0})
        if "SZONE" in locs and (is_spell(meta) or is_trap(meta)):
            if side == "opponent":
                m = _m("opponent_card_in_szone")
                if supplied_by_us:
                    m["notes"].append("card supplied to opponent backrow")
                else:
                    m.update(opponent_action=True, opponent_choice=True,
                             opponent_deck_dep=True,
                             opponent_specific_resource=True)
                if is_trap(meta) and not supplied_by_us:
                    m["notes"].append("opponent trap set-turn rule applies")
            else:
                m = _m("set_card",
                       hand_cards=[owner_card] if owner_card else [])
                if is_trap(meta):
                    m["notes"].append("trap set-turn rule applies")
                    m["turns"] = max(m["turns"], 2)
            opts.append({"status": "base", "goal_key": goal_key(goal),
                         "assumption": "set_to_szone", "metrics": m,
                         "depth": 0})
        if "FZONE" in locs and is_spell(meta):
            if side == "opponent":
                m = _m("opponent_field_spell")
                if not supplied_by_us:
                    m.update(opponent_action=True, opponent_choice=True,
                             opponent_deck_dep=True,
                             opponent_specific_resource=True)
            else:
                m = _m("activate_field_spell", hand_cards=[owner_card])
            opts.append({"status": "base", "goal_key": goal_key(goal),
                         "assumption": "field_spell_activate", "metrics": m,
                         "depth": 0})
        if "DECK" in locs:
            m = _m("card_in_deck", notes=["requires draw/search"],
                   opponent_deck_dep=(side == "opponent" and not supplied_by_us))
            opts.append({"status": "base", "goal_key": goal_key(goal),
                         "assumption": "in_deck", "metrics": m, "depth": 0})
        return opts or None
    if k == "trap_ready":
        m = _m("wait_one_turn_for_trap", turns=2)
        if side == "opponent":
            m.update(opponent_action=True, opponent_choice=True)
        return [{"status": "base", "goal_key": goal_key(goal),
                 "assumption": "wait_one_turn", "metrics": m, "depth": 0}]
    if k == "cost":
        cost = goal.get("cost")
        if cost in ("pay_lp", "send_self_to_grave", "banish_self",
                    "change_position"):
            m = _m("cost_" + str(cost))
            if cost == "send_self_to_grave" and owner_card:
                m["notes"].append("pays cost with source card %s" % owner_card)
            return [{"status": "base", "goal_key": goal_key(goal),
                     "assumption": "cost_" + str(cost), "metrics": m,
                     "depth": 0}]
        if cost == "discard" and not (goal.get("target")):
            return [{"status": "base", "goal_key": goal_key(goal),
                     "assumption": "cost_discard_any", "metrics": _m(
                         "cost_discard", unresolved=["discard_card_unknown"]),
                     "depth": 0}]
        return None
    if k in _BASE_PREDICATE_KINDS:
        return [{"status": "base", "goal_key": goal_key(goal),
                 "assumption": "game_state_" + k,
                 "metrics": _m("assumed_game_state_" + k,
                               notes=["unverified_predicate:" + k]),
                 "depth": 0}]
    if k == "event_reason":
        return [{"status": "base", "goal_key": goal_key(goal),
                 "assumption": "trigger_detail", "metrics": _m(),
                 "depth": 0}]
    return [{"status": "base", "goal_key": goal_key(goal),
             "assumption": "unmodeled_" + str(k),
             "metrics": _m("unmodeled_" + str(k),
                           unresolved=["unmodeled_requirement:" + str(k)]),
             "depth": 0}]
