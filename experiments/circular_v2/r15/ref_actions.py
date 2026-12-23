"""Legal decisions, battle and turn flow for the R15 extended MiniDuel."""
from dataclasses import replace

from ..r14.vgame_state import add, count, move, thaw, total
from .ref_cards import REF_CARDS, atk_of
from .ref_resolve import (activate_action, resolve_pending, spell_legal)
from .ref_zones import (draw_chance, mod, remove_and_destroy, ss_allowed,
                        trigger_delayed)


def _attack_outcomes(state, p, attacker, defender=None):
    o = 1 - p
    a = atk_of(attacker)
    st = replace(state, attacked=True)
    if defender is None:
        lp = list(st.lp); lp[o] -= a
        win = p if lp[o] <= 0 else st.winner
        return [(replace(st, lp=tuple(lp), winner=win), 1.0)]
    d = atk_of(defender)
    if a > d:
        st2 = remove_and_destroy(st, o, defender)
        lp = list(st2.lp); lp[o] -= (a - d)
        win = p if lp[o] <= 0 else st2.winner
        return [(replace(st2, lp=tuple(lp), winner=win), 1.0)]
    if a == d:
        st2 = remove_and_destroy(st, p, attacker)
        st2 = remove_and_destroy(st2, o, defender)
        return [(st2, 1.0)]
    return [(remove_and_destroy(st, p, attacker), 1.0)]


def _end_turn_outcomes(state):
    p = state.active
    if state.ply + 1 >= state.horizon:
        return [(replace(state, winner=3), 1.0)]
    nxt = 1 - p
    hopt = frozenset(e for e in state.hopt_used if e[0] != p)
    base = replace(state, active=nxt, ply=state.ply + 1, phase="act",
                   pending=None, normal_used=False, special_used=False,
                   attacked=False, gy_used=False, restrictions=frozenset(),
                   hopt_used=hopt)
    if total(base.deck[nxt]) < 1:
        return [(replace(base, winner=p), 1.0)]
    out = []
    for drawn, prob in draw_chance(base, nxt, 1, "hand"):
        out.append((trigger_delayed(drawn, nxt), prob))
    return out


def legal_decisions(state):
    """Return list of (label, [(next_state, prob), ...])."""
    if state.winner is not None:
        return []
    if state.phase == "respond":
        responder = 1 - state.active
        out = [("pass", resolve_pending(state, negated=False))]
        if count(state.hand[responder], "neg") > 0:
            hand = thaw(state.hand[responder]); gy = thaw(state.gy[responder])
            move(hand, "neg", 1); add(gy, "neg", 1)
            st = mod(state, responder, hand=hand, gy=gy)
            out.append(("negate", resolve_pending(st, negated=True)))
        return out
    p = state.active
    o = 1 - p
    out = []
    hand = thaw(state.hand[p]); field = thaw(state.field[p])
    gy = thaw(state.gy[p])
    if not state.normal_used and total(state.field[p]) < 5:
        for name, n in sorted(hand.items()):
            if n > 0 and REF_CARDS.get(name, {}).get("normal"):
                h2, f2 = dict(hand), dict(field)
                move(h2, name, 1); add(f2, name, 1)
                out.append(("normal:%s" % name, [
                    (mod(state, p, hand=h2, field=f2, normal_used=True),
                     1.0)]))
    if not state.special_used and hand.get("big", 0) > 0 and \
            field.get("res", 0) > 0 and total(state.field[p]) < 5 and \
            ss_allowed(state, p):
        h2, f2, g2 = dict(hand), dict(field), dict(gy)
        move(h2, "big", 1); move(f2, "res", 1); add(g2, "res", 1)
        add(f2, "big", 1)
        out.append(("ss_big", [(mod(state, p, hand=h2, field=f2, gy=g2,
                                    special_used=True), 1.0)]))
    if not state.gy_used and gy.get("gy_res", 0) > 0 and \
            thaw(state.deck[p]).get("res", 0) > 0 and \
            total(state.field[p]) < 5 and ss_allowed(state, p):
        g2, f2 = dict(gy), dict(field)
        d2 = thaw(state.deck[p]); b2 = thaw(state.banished[p])
        move(g2, "gy_res", 1); add(b2, "gy_res", 1)
        move(d2, "res", 1); add(f2, "res", 1)
        out.append(("gy_res", [(mod(state, p, gy=g2, field=f2, deck=d2,
                                    banished=b2, gy_used=True), 1.0)]))
    for name, n in sorted(hand.items()):
        info = REF_CARDS.get(name, {})
        if n <= 0 or not info.get("spell"):
            continue
        if info.get("hopt") and (p, name) in state.hopt_used:
            continue
        if not spell_legal(state, p, name):
            continue
        if name in ("destroy", "banish", "bounce"):
            for target in sorted(thaw(state.field[o])):
                out.append(("activate:%s:target=%s" % (name, target),
                            activate_action(state, p, name, target)))
        else:
            out.append(("activate:%s" % name,
                        activate_action(state, p, name)))
    if not state.attacked and total(state.field[p]) > 0:
        if total(state.field[o]) == 0:
            for attacker in sorted(field):
                out.append(("attack:direct:%s" % attacker,
                            _attack_outcomes(state, p, attacker, None)))
        else:
            for attacker in sorted(field):
                for defender in sorted(thaw(state.field[o])):
                    out.append(("attack:%s>%s" % (attacker, defender),
                                _attack_outcomes(state, p, attacker, defender)))
    out.append(("end_turn", _end_turn_outcomes(state)))
    seen, uniq = set(), []
    for label, outcomes in out:
        if label in seen:
            continue
        seen.add(label)
        uniq.append((label, outcomes))
    return uniq
