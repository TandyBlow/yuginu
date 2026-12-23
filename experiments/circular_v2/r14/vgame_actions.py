"""Action generation with chance outcomes (Fraction probabilities)."""
from dataclasses import replace
from fractions import Fraction

from .vgame_effects import (apply_effect_actions, _apply_draw_op,
                            _on_destroy_states)
from .vgame_rules_low import (_combo_dist, _self_key, _reqs_ok, _pay_costs,
                              _ss_allowed, _apply_simple)
from .vgame_state import (add, count, freeze, is_starred, move, state_key,
                          strip_star, star, thaw, total)


def legal_actions(state, rules):
    """Return list of (label, outcomes[(state, prob)])."""
    cards = rules["cards"]
    out = []
    # Normal summon
    if not state.normal_used and total(state.field) < state.field_limit:
        for key, n in state.hand:
            name = strip_star(key)
            if cards.get(name, {}).get("normal") and n > 0 and not is_starred(key):
                hand, field = thaw(state.hand), thaw(state.field)
                move(hand, key, 1); add(field, name, 1)
                ns = replace(state, hand=freeze(hand), field=freeze(field),
                             normal_used=True)
                out.append(("normal:%s" % name, [(ns, Fraction(1))]))
    # Hand effects
    for key, n in state.hand:
        if n <= 0:
            continue
        name = strip_star(key)
        card = cards.get(name)
        if not card:
            continue
        for eff in card.get("effects") or ():
            if eff.get("zone") != "hand":
                continue
            if eff.get("searched_only") and not is_starred(key):
                continue
            if eff.get("hopt") and name in state.hopt_used:
                continue
            out.extend(apply_effect_actions(state, rules, name, eff, key))
    # Field effects
    for key, n in state.field:
        name = key
        card = cards.get(name)
        if not card or n <= 0:
            continue
        for eff in card.get("effects") or ():
            if eff.get("zone") != "field":
                continue
            if eff.get("hopt") and name in state.hopt_used:
                continue
            out.extend(apply_effect_actions(state, rules, name, eff, name))
    # GY effects
    for key, n in state.gy:
        name = key
        card = cards.get(name)
        if not card or n <= 0:
            continue
        for eff in card.get("effects") or ():
            if eff.get("zone") != "gy":
                continue
            if eff.get("hopt") and name in state.hopt_used:
                continue
            out.extend(apply_effect_actions(state, rules, name, eff, name))
    # De-duplicate identical (label, outcome-set)
    seen, uniq = set(), []
    for label, outcomes in out:
        sig = (label, tuple(sorted(
            (repr(state_key(s)), str(p)) for s, p in outcomes)))
        if sig not in seen:
            seen.add(sig)
            uniq.append((label, outcomes))
    return uniq
