"""Unified five-card hand state model (build_state + snapshot)."""
from experiments.circular_v2.r23 import identity as ID
from experiments.circular_v2.r23 import state as ST
from experiments.circular_v2.r231 import patches
from experiments.circular_v2.r231.patch_locks import _normal_slots

from .model_checks import (CAPACITY, OPP_ZONES, ZONES, _is_real,
                           _setup_field, _take_from_deck, conservation,
                           count_cards, validate_hand, zone_of)


def build_state(deck, hand, opts=None, strict=True):
    """Construct a state: remaining deck multiset = deck - hand + setup."""
    patches.install()
    from . import patch_r24
    patch_r24.install()
    opts = dict(opts or {})
    hand = [int(x) for x in hand]
    check = validate_hand(deck, hand)
    if strict and not check["ok"]:
        raise ValueError("hand entities not in deck: %r"
                         % (check["missing_from_deck"],))
    st = ST.make_initial(list(deck.get("main") or ()), hand,
                         extra_cids=list(deck.get("extra") or ()))
    st.flags["hand_outside_deck"] = check["hand_outside_deck"]
    st.flags["turn_player"] = int(opts.get("turn_player") or 0)
    st.flags["phase"] = opts.get("phase") or st.phase
    for cid in opts.get("grave") or ():
        _take_from_deck(st, cid)
        st.grave.append(st.new_inst(int(cid), prov="setup_grave",
                                    faceup=True))
    for cid in opts.get("field") or ():
        _take_from_deck(st, cid)
        _setup_field(st, int(cid))
    for cid in opts.get("banished") or opts.get("removed") or ():
        _take_from_deck(st, cid)
        st.removed.append(st.new_inst(int(cid), prov="setup_removed",
                                      faceup=True))
    for cid in opts.get("opp_field") or ():
        st.opp["mzone"].append(st.new_inst(int(cid), prov="opp_initial",
                                           faceup=True))
    for cid in opts.get("opp_szone") or ():
        st.opp["szone"].append(st.new_inst(int(cid), prov="opp_initial",
                                           faceup=True))
    for cid in opts.get("opp_hand") or ():
        st.opp["hand"].append(st.new_inst(int(cid), prov="opp_initial",
                                          faceup=True))
    st.normal_used = int(opts.get("normal_used") or 0)
    st.extra_normal = int(opts.get("extra_normal") or 0)
    for hk in opts.get("used_hopt") or ():
        st.hopt.add(str(hk))
    for lk in opts.get("locks") or ():
        kind = lk if isinstance(lk, str) else lk.get("kind")
        if kind:
            st.locks.append({"kind": kind, "fn": None,
                             "resolved_on_action": True, "turn": True})
    if opts.get("turn"):
        st.turn = int(opts["turn"])
    if opts.get("phase"):
        st.phase = opts["phase"]
    if opts.get("lp") is not None:
        st.lp = int(opts["lp"])
    st.flags["initial_total"] = count_cards(st)
    return st


def _zs(zone):
    out = []
    for x in zone:
        cid = int(x.get("cid") or 0)
        item = {"uid": x.get("uid"), "cid": cid,
                "token": bool(x.get("token")),
                "faceup": bool(x.get("faceup")),
                "prov": x.get("prov"),
                "origin_extra": bool(x.get("origin_extra")),
                "set_turn": x.get("set_turn"),
                "ready_same_turn": bool(x.get("ready_same_turn")),
                "enter_turn": x.get("enter_turn")}
        if cid > 0 and not item["token"]:
            item["name"] = ID.name(cid)
        out.append(item)
    return out


def snapshot(state):
    """Serializable snapshot of every zone and mutable counter."""
    return {
        "deck": {int(c): int(n) for c, n in sorted(state.deck.items())
                 if n > 0},
        "extra": {int(c): int(n) for c, n in sorted(state.extra.items())
                  if n > 0},
        "hand": _zs(state.hand), "mzone": _zs(state.mzone),
        "emz": _zs(state.emz), "szone": _zs(state.szone),
        "fzone": _zs(state.fzone), "pzone": _zs(state.pzone),
        "grave": _zs(state.grave), "removed": _zs(state.removed),
        "opp": {z: _zs(state.opp.get(z) or ()) for z in OPP_ZONES},
        "opp_deck": {int(c): int(n)
                     for c, n in sorted((state.opp.get("deck") or {}).items())
                     if n > 0},
        "normal_used": state.normal_used,
        "extra_normal": state.extra_normal,
        "normal_slots": _normal_slots(state),
        "hopt": sorted(state.hopt),
        "locks": [{"kind": lk.get("kind"), "card": lk.get("card"),
                   "effect": lk.get("effect"), "turn": lk.get("turn")}
                  for lk in state.locks],
        "pending": [{"cid": p.get("cid"), "eid": p.get("eid"),
                     "event_type": p.get("event_type"),
                     "inst_uid": p.get("inst_uid")}
                    for p in (state.pending or ())],
        "flags": {k: v for k, v in state.flags.items()
                  if k in ("extra_summoned", "fetched", "deck_sent",
                           "extra_normal_effects", "trap_same_turn_effects",
                           "interaction_used", "utility_used",
                           "static_extra_normal_used", "tribute_summons",
                           "phase", "turn_player")},
        "drawn": state.drawn, "lp": state.lp, "turn": state.turn,
        "phase": state.phase, "total_cards": count_cards(state),
    }
