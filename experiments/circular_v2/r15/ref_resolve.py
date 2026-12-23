"""Spell legality, activation costs and pending-resolution for R15 MiniDuel."""
from dataclasses import replace

from ..r14.vgame_state import add, count, move, thaw, total
from .ref_cards import REF_CARDS
from .ref_zones import (bounce_to_hand, draw_chance, mod, remove_and_banish,
                        remove_and_destroy, ss_allowed)


def _damage(base, p, o, dmg, resolved=False):
    lp = list(base.lp)
    lp[o] -= int(dmg)
    win = p if lp[o] <= 0 else base.winner
    return (replace(base, lp=tuple(lp), winner=win, resolved=resolved), 1.0)


def _search(base, p, card):
    deck, hand = thaw(base.deck[p]), thaw(base.hand[p])
    if deck.get(card, 0) <= 0:
        return [(base, 1.0)]
    move(deck, card, 1); add(hand, card, 1)
    return [(mod(base, p, deck=deck, hand=hand), 1.0)]


def _ss_deck(base, p, card):
    deck, field = thaw(base.deck[p]), thaw(base.field[p])
    if total(base.field[p]) >= 5 or not ss_allowed(base, p) or \
            deck.get(card, 0) <= 0:
        return [(base, 1.0)]
    move(deck, card, 1); add(field, card, 1)
    return [(mod(base, p, deck=deck, field=field), 1.0)]


def resolve_pending(state, negated=False):
    caster, spell, target = state.pending
    base = replace(state, phase="act", pending=None)
    if negated:
        return [(base, 1.0)]
    p, o = caster, 1 - caster
    if spell == "altwin":
        return [(replace(base, winner=p), 1.0)]
    if spell == "syn_a":
        return [(replace(base, winner=p), 1.0)]
    if spell == "syn_c":
        return [_damage(base, p, o, 1200)]
    if spell in ("burn2", "hopt_burn", "reactor"):
        return [_damage(base, p, o, {"burn2": 2000, "hopt_burn": 1200,
                                     "reactor": 2500}[spell])]
    if spell == "double_burn":
        lp = list(base.lp); lp[o] -= 2000; lp[p] -= 2000
        if lp[o] <= 0 and lp[p] <= 0:
            win = 2
        elif lp[o] <= 0:
            win = p
        elif lp[p] <= 0:
            win = o
        else:
            win = base.winner
        return [(replace(base, lp=tuple(lp), winner=win), 1.0)]
    if spell == "target":
        ban_o = thaw(base.banished[o])
        for k, v in thaw(base.field[o]).items():
            add(ban_o, k, v)
        base2 = mod(base, o, field={}, banished=ban_o)
        return [_damage(base2, p, o, 2500, resolved=True)]
    if spell == "draw2":
        return draw_chance(base, p, 2, "hand")
    if spell == "lock_draw":
        base = replace(base, restrictions=base.restrictions | {(p, "no_ss")})
        return draw_chance(base, p, 2, "hand")
    if spell == "mill":
        n = min(2, total(base.deck[p]))
        return [(base, 1.0)] if n <= 0 else draw_chance(base, p, n, "gy")
    if spell in ("search_big", "search_res", "core_search", "search_start"):
        card = {"search_big": "big", "search_res": "res",
                "core_search": "core_a", "search_start": "starter"}[spell]
        return _search(base, p, card)
    if spell in ("ss_res", "starter", "starter2", "pair_a", "core_ss"):
        card = {"ss_res": "res", "starter": "big", "starter2": "big",
                "pair_a": "big", "core_ss": "core_b"}[spell]
        return _ss_deck(base, p, card)
    if spell == "revive_big":
        gy, field = thaw(base.gy[p]), thaw(base.field[p])
        if total(base.field[p]) >= 5 or not ss_allowed(base, p) or \
                gy.get("big", 0) <= 0:
            return [(base, 1.0)]
        move(gy, "big", 1); add(field, "big", 1)
        return [(mod(base, p, gy=gy, field=field), 1.0)]
    if spell == "future_ss":
        due = base.ply + 2
        delayed = tuple(sorted(base.delayed + ((p, "ss_big", due),)))
        return [(replace(base, delayed=delayed), 1.0)]
    if spell == "destroy":
        if target and count(base.field[o], target) > 0:
            return [(remove_and_destroy(base, o, target), 1.0)]
        return [(base, 1.0)]
    if spell == "banish":
        if target and count(base.field[o], target) > 0:
            return [(remove_and_banish(base, o, target), 1.0)]
        return [(base, 1.0)]
    if spell == "bounce":
        if target and count(base.field[o], target) > 0:
            return [(bounce_to_hand(base, o, target), 1.0)]
        return [(base, 1.0)]
    return [(base, 1.0)]


def spell_legal(state, p, spell):
    o = 1 - p
    deck = thaw(state.deck[p]); field = thaw(state.field[p])
    gy = thaw(state.gy[p]); hand = thaw(state.hand[p])
    ssok = ss_allowed(state, p)
    if spell in ("draw2", "lock_draw"):
        return total(state.deck[p]) >= 2
    if spell == "mill":
        return total(state.deck[p]) >= 1
    if spell == "search_big":
        return deck.get("big", 0) >= 1
    if spell == "search_res":
        return deck.get("res", 0) >= 1
    if spell == "core_search":
        return deck.get("core_a", 0) >= 1
    if spell == "ss_res":
        return deck.get("res", 0) >= 1 and total(state.field[p]) < 5 and ssok
    if spell in ("destroy", "banish", "bounce"):
        return total(state.field[o]) >= 1
    if spell == "altwin":
        return total(state.field[p]) >= 2
    if spell in ("syn_a", "syn_c"):
        return hand.get("syn_b", 0) >= 1
    if spell in ("burn2", "hopt_burn", "double_burn"):
        return True
    if spell in ("starter", "starter2"):
        return deck.get("big", 0) >= 1 and total(state.field[p]) < 5 and ssok
    if spell == "pair_a":
        return (hand.get("pair_b", 0) >= 1 and deck.get("big", 0) >= 1 and
                total(state.field[p]) < 5 and ssok)
    if spell == "search_start":
        return deck.get("starter", 0) >= 1
    if spell == "reactor":
        return field.get("catalyst", 0) >= 1
    if spell == "revive_big":
        return gy.get("big", 0) >= 1 and total(state.field[p]) < 5 and ssok
    if spell == "future_ss":
        return deck.get("big", 0) >= 1
    if spell == "core_ss":
        return (field.get("core_a", 0) >= 1 and deck.get("core_b", 0) >= 1
                and total(state.field[p]) < 5 and ssok)
    if spell == "target":
        return (field.get("core_a", 0) >= 1 and field.get("core_b", 0) >= 1
                and total(state.field[o]) >= 1)
    return False


def activate_action(state, p, spell, target=None):
    o = 1 - p
    hand = thaw(state.hand[p]); gy = thaw(state.gy[p])
    move(hand, spell, 1); add(gy, spell, 1)
    if spell == "reactor":
        field = thaw(state.field[p])
        if move(field, "catalyst", 1):
            add(gy, "catalyst", 1)
            state = mod(state, p, field=field)
    if spell == "pair_a" and hand.get("pair_b", 0) > 0:
        move(hand, "pair_b", 1); add(gy, "pair_b", 1)
    if spell == "syn_a" and hand.get("syn_b", 0) > 0:
        move(hand, "syn_b", 1); add(gy, "syn_b", 1)
    st = mod(state, p, hand=hand, gy=gy)
    if REF_CARDS.get(spell, {}).get("hopt"):
        st = replace(st, hopt_used=st.hopt_used | {(p, spell)})
    st = replace(st, pending=(p, spell, target))
    if count(st.hand[o], "neg") > 0:
        return [(replace(st, phase="respond"), 1.0)]
    return resolve_pending(st, negated=False)
