"""Low-level virtual effect requirements, costs and simple ops."""
from dataclasses import replace
from fractions import Fraction
from math import comb

from .vgame_state import (add, count, freeze, is_starred, move, state_key,
                          strip_star, star, thaw, total)


def _combo_dist(deck, n):
    """All unordered n-card draws from deck counts with probabilities."""
    names = [k for k, v in deck.items() if v > 0 and not is_starred(k)]
    out = []

    def rec(i, left, chosen, ways):
        if i == len(names):
            if left == 0:
                out.append((dict(chosen), ways))
            return
        name = names[i]
        max_take = min(deck[name], left)
        for k in range(max_take + 1):
            if k:
                chosen[name] = k
            rec(i + 1, left - k, chosen, ways * comb(deck[name], k))
            if k:
                del chosen[name]

    rec(0, n, {}, 1)
    den = comb(sum(deck.values()), n) if sum(deck.values()) >= n else 0
    if den == 0:
        return []
    return [(c, Fraction(w, den)) for c, w in out]


def _self_key(state, name, zone, key, searched_only=False):
    if zone == "hand":
        if key in state.hand:
            return key
        s = star(name)
        if searched_only and count(state.hand, s) > 0:
            return s
        if count(state.hand, name) > 0:
            return name
    return key


def _reqs_ok(state, reqs):
    h = thaw(state.hand)
    for req in reqs or ():
        kind = req[0]
        if kind == "deck_has" and count(state.deck, req[1]) < 1:
            return False
        if kind == "deck_size_ge" and total(state.deck) < int(req[1]):
            return False
        if kind == "hand_has" and h.get(req[1], 0) < int(req[2] if len(req) > 2 else 1):
            return False
        if kind == "hand_exact" and sum(h.values()) != int(req[1]):
            return False
        if kind == "hand_size_le" and sum(h.values()) > int(req[1]):
            return False
        if kind == "field_has" and count(state.field, req[1]) < 1:
            return False
        if kind == "gy_has" and count(state.gy, req[1]) < 1:
            return False
        if kind == "opp_field_any" and total(state.opp_field) < 1:
            return False
        if kind == "lp_opp_le" and state.lp_opp > int(req[1]):
            return False
        if kind == "flag" and req[1] not in state.flags:
            return False
        if kind == "turn_ge" and state.turn < int(req[1]):
            return False
    return True


def _pay_costs(state, costs, name, zone, key):
    hand, field, gy, ban = (thaw(state.hand), thaw(state.field),
                            thaw(state.gy), thaw(state.banished))
    for cost in costs or ():
        kind = cost[0]
        if kind == "self":
            dest = cost[1]
            if zone == "hand":
                if not move(hand, key, 1):
                    return None
            elif zone == "field":
                if not move(field, name, 1):
                    return None
            elif zone == "gy":
                if not move(gy, name, 1):
                    return None
            if dest == "gy":
                add(gy, strip_star(name), 1)
            elif dest == "banish":
                add(ban, strip_star(name), 1)
        elif kind == "discard":
            target = cost[1]
            if hand.get(target, 0) > 0:
                move(hand, target, 1)
            elif hand.get(star(target), 0) > 0:
                move(hand, star(target), 1)
            else:
                return None
            add(gy, strip_star(target), 1)
        elif kind == "send_field":
            if not move(field, cost[1], 1):
                return None
            add(gy, strip_star(cost[1]), 1)
        else:
            return None
    return replace(state, hand=freeze(hand), field=freeze(field),
                   gy=freeze(gy), banished=freeze(ban))


def _ss_allowed(state, name):
    if "no_ss" in state.restrictions:
        return False
    for r in state.restrictions:
        if r.startswith("ss_only:") and r.split(":", 1)[1] != name:
            return False
    return total(state.field) < state.field_limit


def _apply_simple(state, op, name, key, rules):
    """Apply deterministic op; return next state or None."""
    kind = op[0]
    if kind == "add_deck":
        target = op[1]
        if count(state.deck, target) < 1:
            return None
        deck = thaw(state.deck); hand = thaw(state.hand)
        move(deck, target, 1)
        hkey = star(target) if target in rules["flag_names"] else target
        add(hand, hkey, 1)
        return replace(state, deck=freeze(deck), hand=freeze(hand),
                       flags=state.flags | {"effect_added"})
    if kind == "send_deck_gy":
        target = op[1]
        if count(state.deck, target) < 1:
            return None
        deck, gy = thaw(state.deck), thaw(state.gy)
        move(deck, target, 1); add(gy, target, 1)
        return replace(state, deck=freeze(deck), gy=freeze(gy))
    if kind == "ss_deck":
        target = op[1]
        if count(state.deck, target) < 1 or not _ss_allowed(state, target):
            return None
        deck, field = thaw(state.deck), thaw(state.field)
        move(deck, target, 1); add(field, target, 1)
        return replace(state, deck=freeze(deck), field=freeze(field))
    if kind == "ss_self":
        target = strip_star(key)
        if not _ss_allowed(state, target):
            return None
        hand, field = thaw(state.hand), thaw(state.field)
        if not move(hand, key, 1):
            return None
        add(field, target, 1)
        return replace(state, hand=freeze(hand), field=freeze(field))
    if kind == "restrict":
        return replace(state, restrictions=state.restrictions | {op[1]})
    if kind == "burn":
        return replace(state, lp_opp=state.lp_opp - int(op[1]),
                       flags=state.flags | {"burned"})
    if kind == "set_flag":
        return replace(state, flags=state.flags | {op[1]})
    return None
