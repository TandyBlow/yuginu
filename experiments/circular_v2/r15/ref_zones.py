"""Zone moves, draw chance, destroy/banish/bounce and delayed triggers."""
from dataclasses import replace

from ..r14.vgame_rules_low import _combo_dist
from ..r14.vgame_state import add, freeze, move, thaw, total
from .ref_cards import REF_CARDS


def mod(state, p, *, hand=None, deck=None, field=None, gy=None,
        banished=None, **chg):
    def upd(name, new):
        if new is None:
            return getattr(state, name)
        outer = list(getattr(state, name))
        outer[p] = freeze(new)
        return tuple(outer)
    return replace(state, hand=upd("hand", hand), deck=upd("deck", deck),
                   field=upd("field", field), gy=upd("gy", gy),
                   banished=upd("banished", banished), **chg)


def draw_chance(state, p, n, dest="hand"):
    if n <= 0:
        return [(state, 1.0)]
    deck = thaw(state.deck[p])
    if total(state.deck[p]) < n:
        return []
    out = []
    for chosen, pfrac in _combo_dist(deck, n):
        d2 = dict(deck)
        dst = thaw(state.hand[p] if dest == "hand" else state.gy[p])
        for k, v in chosen.items():
            move(d2, k, v)
            add(dst, k, v)
        if dest == "hand":
            ns = mod(state, p, hand=dst, deck=d2)
        else:
            ns = mod(state, p, gy=dst, deck=d2)
        out.append((ns, float(pfrac)))
    return out


def ss_allowed(state, p):
    return (p, "no_ss") not in state.restrictions


def destroy_benefit(state, owner, card):
    info = REF_CARDS.get(card, {})
    if info.get("destroy_benefit") != "ss_res_deck":
        return state
    if total(state.field[owner]) >= 5 or not ss_allowed(state, owner):
        return state
    deck, field = thaw(state.deck[owner]), thaw(state.field[owner])
    if deck.get("res", 0) <= 0:
        return state
    move(deck, "res", 1)
    add(field, "res", 1)
    return mod(state, owner, deck=deck, field=field)


def remove_and_destroy(state, owner, card):
    gy, field = thaw(state.gy[owner]), thaw(state.field[owner])
    if not move(field, card, 1):
        return state
    add(gy, card, 1)
    state = mod(state, owner, field=field, gy=gy)
    return destroy_benefit(state, owner, card)


def remove_and_banish(state, owner, card):
    ban, field = thaw(state.banished[owner]), thaw(state.field[owner])
    if not move(field, card, 1):
        return state
    add(ban, card, 1)
    return mod(state, owner, field=field, banished=ban)


def bounce_to_hand(state, owner, card):
    hand, field = thaw(state.hand[owner]), thaw(state.field[owner])
    if not move(field, card, 1):
        return state
    add(hand, card, 1)
    return mod(state, owner, field=field, hand=hand)


def trigger_delayed(state, owner):
    """Apply start-of-turn delayed effects due at state.ply for owner."""
    due_now = [e for e in state.delayed if e[0] == owner and e[2] <= state.ply]
    if not due_now:
        return state
    keep = tuple(e for e in state.delayed if e not in due_now)
    st = replace(state, delayed=keep)
    for _o, kind, _due in sorted(due_now):
        if kind == "ss_big":
            deck, field = thaw(st.deck[owner]), thaw(st.field[owner])
            if deck.get("big", 0) > 0 and total(st.field[owner]) < 5 and \
                    ss_allowed(st, owner):
                move(deck, "big", 1); add(field, "big", 1)
                st = mod(st, owner, deck=deck, field=field)
    return st
