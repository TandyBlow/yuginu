"""Legal decisions, battle and turn flow for MiniDuel."""
from dataclasses import replace

from .duel_cards import DUEL_CARDS, atk_of
from .duel_spells import (_mod, _draw_chance, _remove_and_destroy,
                          _spell_legal, _activate_action, resolve_pending)
from .vgame_state import add, count, freeze, move, thaw, total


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
        st2 = _remove_and_destroy(st, o, defender)
        lp = list(st2.lp); lp[o] -= (a - d)
        win = p if lp[o] <= 0 else st2.winner
        return [(replace(st2, lp=tuple(lp), winner=win), 1.0)]
    if a == d:
        st2 = _remove_and_destroy(st, p, attacker)
        st2 = _remove_and_destroy(st2, o, defender)
        return [(st2, 1.0)]
    st2 = _remove_and_destroy(st, p, attacker)
    return [(st2, 1.0)]


def legal_decisions(state, rules=None):
    """Return list of (label, [(next_state, prob), ...])."""
    if state.winner is not None:
        return []
    if state.phase == "respond":
        responder = 1 - state.active
        out = [("pass", resolve_pending(state, negated=False))]
        if count(state.hand[responder], "neg") > 0:
            hand = thaw(state.hand[responder])
            gy = thaw(state.gy[responder])
            move(hand, "neg", 1); add(gy, "neg", 1)
            st = _mod(state, responder, hand=hand, gy=gy)
            out.append(("negate", resolve_pending(st, negated=True)))
        return out
    p = state.active
    o = 1 - p
    out = []
    hand = thaw(state.hand[p])
    field = thaw(state.field[p])
    gy = thaw(state.gy[p])
    # normal summon
    if not state.normal_used and total(state.field[p]) < 5:
        for name, n in sorted(hand.items()):
            if n > 0 and DUEL_CARDS.get(name, {}).get("normal"):
                h2 = dict(hand); f2 = dict(field)
                move(h2, name, 1); add(f2, name, 1)
                out.append(("normal:%s" % name, [
                    (_mod(state, p, hand=h2, field=f2, normal_used=True), 1.0)]))
    # special summon big by tributing res
    if not state.special_used and hand.get("big", 0) > 0 and \
            field.get("res", 0) > 0 and total(state.field[p]) < 5:
        h2, f2 = dict(hand), dict(field); g2 = dict(gy)
        move(h2, "big", 1); move(f2, "res", 1); add(g2, "res", 1)
        add(f2, "big", 1)
        out.append(("ss_big", [(_mod(state, p, hand=h2, field=f2, gy=g2,
                                    special_used=True), 1.0)]))
    # GY effect
    if not state.gy_used and gy.get("gy_res", 0) > 0 and \
            thaw(state.deck[p]).get("res", 0) > 0 and \
            total(state.field[p]) < 5:
        g2, f2, d2, b2 = dict(gy), dict(field), thaw(state.deck[p]), \
            thaw(state.banished[p])
        move(g2, "gy_res", 1); add(b2, "gy_res", 1)
        move(d2, "res", 1); add(f2, "res", 1)
        out.append(("gy_res", [(_mod(state, p, gy=g2, field=f2, deck=d2,
                                    banished=b2, gy_used=True), 1.0)]))
    # spells from hand
    for name, n in sorted(hand.items()):
        info = DUEL_CARDS.get(name, {})
        if n <= 0 or not info.get("spell"):
            continue
        spell = info["spell"]
        if not _spell_legal(state, p, spell):
            continue
        if spell == "destroy":
            for target in sorted(thaw(state.field[o])):
                out.append(("activate:destroy:target=%s" % target,
                            _activate_action(state, p, "destroy", target)))
        else:
            out.append(("activate:%s" % spell,
                        _activate_action(state, p, spell)))
    # attack (at most once per turn)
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
    # end turn and start-of-turn draw for next player
    if state.ply + 1 >= state.horizon:
        out.append(("end_turn", [(replace(state, winner=2), 1.0)]))
    else:
        nxt = 1 - p
        base = replace(state, active=nxt, ply=state.ply + 1, phase="act",
                       pending=None, normal_used=False, special_used=False,
                       attacked=False, gy_used=False)
        if total(base.deck[nxt]) < 1:
            out.append(("end_turn", [(replace(base, winner=p), 1.0)]))
        else:
            out.append(("end_turn", _draw_chance(base, nxt, 1, "hand")))
    # basic dedup by label (first wins)
    seen, uniq = set(), []
    for label, outcomes in out:
        if label in seen:
            continue
        seen.add(label)
        uniq.append((label, outcomes))
    return uniq
