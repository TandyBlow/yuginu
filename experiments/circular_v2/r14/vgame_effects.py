"""Virtual effect application with chance branches."""
from dataclasses import replace
from fractions import Fraction

from .vgame_rules_low import _combo_dist, _apply_simple, _reqs_ok, _pay_costs
from .vgame_state import add, count, freeze, is_starred, move, thaw


def _on_destroy_states(state, target, rules):
    out = [state]
    for op in rules.get("on_destroy", {}).get(target, ()):
        nxt = []
        for st in out:
            if op[0] == "opp_ss_deck":
                deck, field = thaw(st.opp_deck), thaw(st.opp_field)
                if deck.get(op[1], 0) > 0:
                    move(deck, op[1], 1); add(field, op[1], 1)
                    nxt.append(replace(st, opp_deck=freeze(deck),
                                       opp_field=freeze(field)))
                else:
                    nxt.append(st)
            else:
                nxt.append(st)
        out = nxt
    return out


def apply_effect_actions(state, rules, name, effect, key):
    """Return list of (label, [(next_state, Fraction prob), ...])."""
    if not _reqs_ok(state, effect.get("require")):
        return []
    if effect.get("searched_only") and not is_starred(key):
        return []
    paid = _pay_costs(state, effect.get("cost"), name, effect.get("zone"), key)
    if paid is None:
        return []
    if effect.get("hopt"):
        paid = replace(paid, hopt_used=paid.hopt_used | {name})
    branches = [("", [(paid, Fraction(1))])]
    for op in effect.get("ops") or ():
        if op[0] in ("draw_top", "mill_top"):
            nxt_branches = []
            for suffix, dist in branches:
                merged = {}
                for st, p in dist:
                    deck = thaw(st.deck)
                    for chosen, cp in _combo_dist(deck, int(op[1])):
                        ns = _apply_draw_op(st, op[0], chosen)
                        if ns is None:
                            continue
                        merged[ns] = merged.get(ns, Fraction(0)) + p * cp
                nxt_branches.append((suffix, list(merged.items())))
            branches = nxt_branches
        elif op[0] == "destroy_opp":
            options = []
            for target, _ in state.opp_field:
                if count(state.opp_field, target) < 1:
                    continue
                for suffix, dist in branches:
                    nd = []
                    for st, p in dist:
                        fld, ogy = thaw(st.opp_field), thaw(st.opp_gy)
                        move(fld, target, 1); add(ogy, target, 1)
                        base = replace(st, opp_field=freeze(fld), opp_gy=freeze(ogy),
                                       flags=st.flags | {"destroyed_opp"})
                        for end in _on_destroy_states(base, target, rules):
                            nd.append((end, p))
                    options.append((suffix + ":target=" + target, nd))
            branches = options or []
        else:
            nxt_branches = []
            for suffix, dist in branches:
                merged = {}
                for st, p in dist:
                    ns = _apply_simple(st, op, name, key, rules)
                    if ns is not None:
                        merged[ns] = merged.get(ns, Fraction(0)) + p
                if merged:
                    nxt_branches.append((suffix, list(merged.items())))
            branches = nxt_branches
    out = []
    for suffix, dist in branches:
        if dist:
            out.append(("activate:%s:%s%s" % (name, effect.get("eid"),
                                             suffix), dist))
    return out


def _apply_draw_op(state, kind, chosen):
    deck, hand, gy = thaw(state.deck), thaw(state.hand), thaw(state.gy)
    dest = hand if kind == "draw_top" else gy
    for k, n in chosen.items():
        if not move(deck, k, n):
            return None
        add(dest, k, n)
    return replace(state, deck=freeze(deck), hand=freeze(hand),
                   gy=freeze(gy))
