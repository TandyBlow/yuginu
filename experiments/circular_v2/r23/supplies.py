"""Resolve normalized supply operations into state transitions."""
from . import matching as M
from .state import state_sig
from .supplies_move import (_DEST, _cand_score, _card_tokens, _fallback_token,
                            _remap_desc, _remove_uid, _src_owner, _to_deck)
from .supplies_ops_board import (_apply_discard, _apply_equip, _apply_flags,
                                  _apply_set_field, _apply_steal,
                                  _apply_zone_change)
from .supplies_ops_summon import (_apply_draw, _apply_search, _apply_send,
                                   _apply_self_summon, _apply_summon,
                                   _apply_tokens)


def add_locks(state, eff):
    for lk in eff.get("locks") or ():
        if not lk.get("resolved_on_action"):
            continue
        state.locks.append({k: lk.get(k) for k in
                            ("card", "effect", "kind", "code", "fn_name",
                             "fn", "turn", "serial", "span",
                             "owner_effect", "resolved_on_action")})


def _choose_move(state, s, cap, move_fn):
    zones = s.get("zones") or ["hand"]
    owner = s.get("owner") or "self"
    filt = s.get("filter") or {}
    cands = M.candidates(state, zones, owner, filt)
    out = []
    for desc in cands[:cap]:
        s2 = state.clone()
        if move_fn(s2, desc):
            out.append(s2)
    return out


def _apply_one(st, eff, src, s, cap):
    k = s.get("kind")
    if k == "self_summon":
        return _apply_self_summon(st, src)
    if k == "summon":
        return _apply_summon(st, s, cap)
    if k in ("search", "to_hand"):
        return _apply_search(st, s, cap)
    if k == "send_to_grave":
        return _apply_send(st, s, cap)
    if k == "draw":
        return _apply_draw(st, s)
    if k == "tokens":
        return _apply_tokens(st, eff, s)
    if k in ("destroy", "banish", "to_deck", "release"):
        return _apply_zone_change(st, s, cap)
    if k in ("set", "place_field"):
        return _apply_set_field(st, s, cap)
    if k == "equip":
        return _apply_equip(st, src, s)
    if k == "steal":
        return _apply_steal(st, s, cap)
    if k == "discard_effect":
        return _apply_discard(st, s, cap)
    if k in ("extra_normal_summon", "trap_same_turn", "interaction",
             "utility", "recover", "position", "overlay"):
        return _apply_flags(st, eff, src, s, k)
    return [st]


def _group_supplies(supplies):
    plain, alts = [], []
    for s in supplies or ():
        if s.get("alt"):
            alts.append(s)
        else:
            plain.append(s)
    groups = [[s] for s in plain]
    if alts:
        groups.append(alts)
    return groups


def apply_supplies(state, eff, src, cap=3):
    groups = _group_supplies(eff.get("supplies") or ())
    states = [state]
    for g in groups:
        nxt, seen = [], set()
        for st in states:
            for s in g:
                for s2 in _apply_one(st, eff, src, s, cap):
                    key = state_sig(s2)
                    if key not in seen:
                        seen.add(key)
                        nxt.append(s2)
                    if len(nxt) >= cap * 3:
                        break
                if len(nxt) >= cap * 3:
                    break
        states = nxt[:cap * 3]
        if not states:
            return []
    return states
