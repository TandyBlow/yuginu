"""Spell resolution, costs and pending-chain responses for MiniDuel."""
from dataclasses import replace
from math import comb

from .duel_cards import DUEL_CARDS, atk_of, is_monster, is_spell
from .duel_state import DState
from .vgame_actions import _combo_dist
from .vgame_state import add, count, freeze, move, thaw, total


def _mod(state, p, *, hand=None, deck=None, field=None, gy=None,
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


def _draw_chance(state, p, n, dest="hand"):
    deck = thaw(state.deck[p])
    if n <= 0:
        return [(state, 1.0)]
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
            ns = _mod(state, p, hand=dst, deck=d2)
        else:
            ns = _mod(state, p, gy=dst, deck=d2)
        out.append((ns, float(pfrac)))
    return out


def _destroy_benefit(state, owner, card):
    info = DUEL_CARDS.get(card, {})
    if info.get("destroy_benefit") != "ss_res_deck":
        return state
    if total(state.field[owner]) >= 5:
        return state
    deck, field = thaw(state.deck[owner]), thaw(state.field[owner])
    if deck.get("res", 0) <= 0:
        return state
    move(deck, "res", 1)
    add(field, "res", 1)
    return _mod(state, owner, deck=deck, field=field)


def _remove_and_destroy(state, owner, card):
    gy = thaw(state.gy[owner])
    field = thaw(state.field[owner])
    if not move(field, card, 1):
        return state
    add(gy, card, 1)
    state = _mod(state, owner, field=field, gy=gy)
    return _destroy_benefit(state, owner, card)


def resolve_pending(state, negated=False):
    caster, spell, target = state.pending
    base = replace(state, phase="act", pending=None)
    if negated:
        return [(base, 1.0)]
    p, o = caster, 1 - caster
    if spell == "altwin":
        return [(replace(base, winner=p), 1.0)]
    if spell == "burn2":
        lp = list(base.lp); lp[o] -= 2000
        win = p if lp[o] <= 0 else base.winner
        return [(replace(base, lp=tuple(lp), winner=win), 1.0)]
    if spell == "draw2":
        return _draw_chance(base, p, 2, "hand")
    if spell == "mill":
        n = min(2, total(base.deck[p]))
        return _draw_chance(base, p, n, "gy")
    if spell in ("search_big", "search_res"):
        target_card = "big" if spell == "search_big" else "res"
        deck, hand = thaw(base.deck[p]), thaw(base.hand[p])
        if deck.get(target_card, 0) <= 0:
            return [(base, 1.0)]
        move(deck, target_card, 1); add(hand, target_card, 1)
        return [(_mod(base, p, deck=deck, hand=hand), 1.0)]
    if spell == "ss_res":
        deck, field = thaw(base.deck[p]), thaw(base.field[p])
        if deck.get("res", 0) <= 0 or total(base.field[p]) >= 5:
            return [(base, 1.0)]
        move(deck, "res", 1); add(field, "res", 1)
        return [(_mod(base, p, deck=deck, field=field), 1.0)]
    if spell == "destroy":
        if not target or count(base.field[o], target) <= 0:
            return [(base, 1.0)]
        return [(_remove_and_destroy(base, o, target), 1.0)]
    if spell in ("starter", "starter2"):
        deck, field = thaw(base.deck[p]), thaw(base.field[p])
        if deck.get("big", 0) <= 0 or total(base.field[p]) >= 5:
            return [(base, 1.0)]
        move(deck, "big", 1); add(field, "big", 1)
        return [(_mod(base, p, deck=deck, field=field), 1.0)]
    if spell == "search_start":
        deck, hand = thaw(base.deck[p]), thaw(base.hand[p])
        if deck.get("starter", 0) <= 0:
            return [(base, 1.0)]
        move(deck, "starter", 1); add(hand, "starter", 1)
        return [(_mod(base, p, deck=deck, hand=hand), 1.0)]
    return [(base, 1.0)]


def _spell_legal(state, p, spell):
    o = 1 - p
    deck = thaw(state.deck[p])
    if spell == "draw2":
        return total(state.deck[p]) >= 2
    if spell == "mill":
        return total(state.deck[p]) >= 1
    if spell == "search_big":
        return deck.get("big", 0) >= 1
    if spell == "search_res":
        return deck.get("res", 0) >= 1
    if spell == "ss_res":
        return deck.get("res", 0) >= 1 and total(state.field[p]) < 5
    if spell == "destroy":
        return total(state.field[o]) >= 1
    if spell == "altwin":
        return total(state.field[p]) >= 2
    if spell == "burn2":
        return True
    if spell in ("starter", "starter2"):
        return deck.get("big", 0) >= 1 and total(state.field[p]) < 5
    if spell == "search_start":
        return deck.get("starter", 0) >= 1
    return False


def _activate_action(state, p, spell, target=None):
    o = 1 - p
    hand = thaw(state.hand[p]); gy = thaw(state.gy[p])
    move(hand, spell, 1); add(gy, spell, 1)
    st = _mod(state, p, hand=hand, gy=gy)
    st = replace(st, pending=(p, spell, target))
    if count(st.hand[o], "neg") > 0:
        return (replace(st, phase="respond"), 1.0) if False else \
            [(replace(st, phase="respond"), 1.0)]
    return resolve_pending(st, negated=False)


