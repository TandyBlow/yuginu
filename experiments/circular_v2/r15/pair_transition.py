"""Apply a legal action to physical slot-ordered decks preserving marginals."""
from collections import Counter

from ..r14.vgame_state import thaw, total


def _state_counts(state, p):
    return Counter(thaw(state.deck[p]))


def _removed_added(state, nxt, p):
    a, b = _state_counts(state, p), _state_counts(nxt, p)
    return a - b, b - a


def _settle_single(state, nxt, decks, rng):
    for p in (0, 1):
        cur = decks[p].multiset()
        if cur != _state_counts(state, p):
            raise RuntimeError("ordered deck out of sync before action")
        removed, added = _removed_added(state, nxt, p)
        if added:
            raise RuntimeError("unexpected card added to deck")
        for name, k in removed.items():
            for _ in range(k):
                pos = decks[p].positions_of(name)
                if not pos:
                    raise RuntimeError("missing card for deck removal: %s" % name)
                u = None if len(pos) == 1 else rng.uniform("remove", p)
                decks[p].remove_card(name, u)
        if decks[p].multiset() != _state_counts(nxt, p):
            raise RuntimeError("ordered deck mismatch after single outcome")
    return nxt


def _find_outcome(state, outcomes, decks, expected):
    for nxt, prob in outcomes:
        ok = True
        for p in (0, 1):
            rem, add = _removed_added(state, nxt, p)
            if rem != expected.get(p, Counter()) or add:
                ok = False
                break
        if ok:
            return nxt
    raise RuntimeError("no outcome matches ordered deck draw")


def _apply_draw(state, label, outcomes, decks, rng):
    p = state.active
    if label in ("activate:draw2", "activate:lock_draw"):
        k = 2
        top = decks[p].peek_cards(k)
        nxt = _find_outcome(state, outcomes, decks,
                            {p: Counter(top), 1 - p: Counter()})
        decks[p].pop_top(k)
        if decks[p].multiset() != _state_counts(nxt, p):
            raise RuntimeError("draw deck mismatch")
        return nxt
    if label == "activate:mill":
        k = min(2, total(state.deck[p]))
        top = decks[p].peek_cards(k)
        nxt = _find_outcome(state, outcomes, decks,
                            {p: Counter(top), 1 - p: Counter()})
        decks[p].pop_top(k)
        if decks[p].multiset() != _state_counts(nxt, p):
            raise RuntimeError("mill deck mismatch")
        return nxt
    if label == "end_turn":
        nxt_p = 1 - p
        new_ply = state.ply + 1
        top = decks[nxt_p].peek_cards(1)
        top_card = top[0]
        remaining = decks[nxt_p].cards()[1:]
        big_avail = remaining.count("big")
        cap = 5 - total(state.field[nxt_p])
        due = [e for e in state.delayed
               if e[0] == nxt_p and e[2] <= new_ply]
        k_big = 0
        for _o, kind, _due in sorted(due):
            if kind == "ss_big" and big_avail > 0 and cap > 0:
                k_big += 1
                big_avail -= 1
                cap -= 1
        expected_nxt = Counter([top_card])
        if k_big:
            expected_nxt["big"] += k_big
        nxt = _find_outcome(state, outcomes, decks,
                            {p: Counter(), nxt_p: expected_nxt})
        decks[nxt_p].pop_top(1)
        for _ in range(k_big):
            pos = decks[nxt_p].positions_of("big")
            if not pos:
                raise RuntimeError("delayed big missing")
            u = None if len(pos) == 1 else rng.uniform("delayed_big", nxt_p)
            idx = pos[0] if u is None else pos[min(len(pos) - 1,
                                                   int(u * len(pos)))]
            decks[nxt_p].order.pop(idx)
        if decks[nxt_p].multiset() != _state_counts(nxt, nxt_p):
            raise RuntimeError("end_turn delayed deck mismatch")
        return nxt
    raise RuntimeError("unexpected multi-outcome label: %s" % label)


def apply_outcome(state, label, outcomes, decks, rng):
    if not outcomes:
        raise RuntimeError("action has no outcomes: %s" % label)
    if len(outcomes) == 1:
        return _settle_single(state, outcomes[0][0], decks, rng)
    return _apply_draw(state, label, outcomes, decks, rng)
