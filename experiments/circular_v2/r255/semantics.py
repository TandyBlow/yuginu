"""Normalized generic action model from R25.1/R25.2/R25.4 semantics."""
from functools import lru_cache

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r252 import schema as S
from experiments.circular_v2.r254 import profile as PR
from .semantics_text import (MOVE_TAGS, SUMMON_EV, _action_tags, _clause,
                             _cost_from_req, _fill_filter, _nflt, _norm_ev,
                             _norm_move, _send_conditions, _upper)


@lru_cache(maxsize=4096)
def card_actions(cid):
    cid = int(cid)
    pr = PR.profile(cid)
    pe = {e.get("eid"): e for e in pr.get("effects") or ()}
    out = []
    for sc in S.card_schemas(cid):
        if not sc:
            continue
        eid = sc.get("effect")
        info = pe.get(eid, {})
        text = _clause(cid, eid)
        conds = list(info.get("conditions") or ())
        trig = sc.get("trigger") or {}
        evs = [_norm_ev(x) for x in (trig.get("events") or
                                     info.get("trigger_events") or ())]
        evs = [e for e in evs if e]
        raw_zones = info.get("zones") or []
        zones = _upper(raw_zones) or _upper(sc.get("source_zones"))
        if not zones:
            zones = ["SZONE", "HAND"] if (C.is_spell(cid) or C.is_trap(cid)) \
                else ["MZONE"]
        send = _send_conditions(text)
        costs, moves, reqs = [], [], []
        raw_discard = any(str(m.get("op")) == "discard" and
                          "HAND" in _upper(m.get("from"))
                          for m in sc.get("moves") or ())
        for c in sc.get("costs") or ():
            k = c.get("cost")
            if k == "discard" and "HAND" not in _upper(c.get("zones")) and \
                    c.get("self"):
                if not raw_discard:
                    moves.append({"op": "discard_effect", "from": ["HAND"],
                                  "to": ["GRAVE"], "self": False, "filter": {},
                                  "count": 1, "targeting": False,
                                  "from_cost_fix": True})
                continue
            costs.append({"kind": k, "zones": _upper(c.get("zones")),
                          "self": bool(c.get("self")),
                          "filter": c.get("filter") or {},
                          "count": int(c.get("min") or 1),
                          "cost_like": False})
        for grp in sc.get("reqs") or ():
            keep = []
            for cl in grp:
                ck = _cost_from_req(cl)
                if ck:
                    costs.append(ck)
                else:
                    keep.append(cl)
            if keep:
                reqs.append(keep)
        for m in sc.get("moves") or ():
            if m.get("op") in ("search", "to_hand", "send_to_grave",
                               "special_summon", "revive", "destroy", "draw",
                               "discard", "to_deck", "set_szone", "banish",
                               "release", "destroy_effect"):
                mv = _norm_move(m)
                if mv["op"] != "draw":
                    _fill_filter(mv, pr.get("supplies") or ())
                if not any(x["op"] == mv["op"] and
                           _nflt(x["filter"]) == _nflt(mv["filter"]) and
                           x["from"] == mv["from"] for x in moves):
                    moves.append(mv)
        ext = None
        if "opp_monster_effect_on_field" in conds:
            ext = "opp_monster_effect_on_field"
        elif "opp_add_to_hand_except_draw" in conds:
            ext = "opp_add_to_hand"
        elif "opp_turn_only" in conds or "opponent_turn" in conds:
            ext = "opponent_turn"
        tkind = None
        if evs and ("TO_GRAVE" in evs or "sent_to_grave" in conds):
            tkind = "grave"
        elif evs and set(evs) & SUMMON_EV:
            tkind = "summon"
        elif evs:
            tkind = "event"
        elif sc.get("kind", "").startswith("trigger"):
            tkind = "unsupported_trigger"
        cl = sc.get("count_limit") or {}
        hopt = cl.get("group") or info.get("hopt_key") or str(cid)
        hopt_n = int(cl.get("n") or info.get("count_limit") or 99)
        out.append({
            "card": cid, "eid": eid, "kind": sc.get("kind"),
            "zones": zones, "events": evs, "tkind": tkind,
            "self_trigger": bool(trig.get("self_event")),
            "field_event": bool(trig.get("field_event")),
            "conditions": conds, "send_cond": send, "external": ext,
            "costs": costs, "reqs": reqs, "moves": moves,
            "tags": _action_tags(moves), "text": text,
            "unmodeled": list(sc.get("unmodeled") or ()),
            "hopt": hopt, "hopt_n": hopt_n,
            "has_effect": bool(moves) or bool(sc.get("self_special"))})
    return tuple(out)


def action_available_now(act):
    return act["tkind"] in (None, "unsupported_trigger") and not act["external"]


def matches(cid, filt):
    return S.matches_filter(int(cid), filt or {})
