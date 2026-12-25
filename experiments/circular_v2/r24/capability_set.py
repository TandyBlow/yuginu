"""Hand capability set R_T(D, H, s): outcomes, partial order, summaries."""
from experiments.circular_v2.r23 import actions as AC
from experiments.circular_v2.r231 import capability as CAP, patches
from experiments.circular_v2.r231 import static_roles as SR
from experiments.circular_v2.r231.patch_locks import _normal_slots

from . import predicates as PR
from . import status as ST
from .dominance import (_consumed_le, _superset, dominates,
                        pareto_frontier, partial_order)


def _hand_can_act(state, uid):
    for a in AC.enumerate_actions(state):
        if a.get("inst_uid") == uid:
            return True
        if uid in (a.get("uids") or ()):
            return True
    return False


def _hand_interacts(cid):
    try:
        cs = patches._semantics(cid)
    except Exception:
        return False
    for e in cs.get("effects") or ():
        zs = e.get("zones") or []
        kinds = {s.get("kind") for s in (e.get("supplies") or ())}
        if "hand" in zs and (kinds & PR.INTERACTION_KINDS):
            return True
        if e.get("trigger_like") and (kinds & PR.INTERACTION_KINDS):
            return True
    return False


def _grave_usable(cid):
    try:
        info = SR.static_info(cid)
    except Exception:
        return False
    return bool(info.get("grave_usable") or info.get("has_revive"))


def _names(cids):
    from experiments.circular_v2.r23 import identity as ID
    return {c: ID.name(c) for c in cids}


def outcome(rec, init_hand, init_deck, init_extra, res):
    st = rec["state"]
    cap = rec["capability"]
    names = _names([x["cid"] for x in st.hand] +
                   [x["cid"] for x in st.mzone + st.emz] +
                   [x["cid"] for x in st.grave])
    hand_uids = {x["uid"] for x in st.hand}
    used_initial = []
    for x in init_hand:
        if x["uid"] not in hand_uids:
            used_initial.append({"uid": x["uid"], "cid": x["cid"],
                                 "name": names.get(x["cid"], "")})
    hand = [{"uid": x["uid"], "cid": x["cid"],
             "name": names.get(x["cid"], "")} for x in st.hand
            if x.get("cid", 0) > 0]
    usable = [h for h in hand if _hand_can_act(st, h["uid"])]
    field = [{"uid": x["uid"], "cid": x["cid"],
              "name": names.get(x["cid"], ""),
              "zone": z, "prov": x.get("prov")}
             for z in ("mzone", "emz") for x in getattr(st, z)
             if x.get("cid", 0) > 0 and not x.get("token")]
    grave = [x["cid"] for x in st.grave if x.get("cid", 0) > 0]
    deck_consumed = {int(c): init_deck.get(c, 0) - int(st.deck.get(c, 0))
                     for c in init_deck
                     if init_deck.get(c, 0) - int(st.deck.get(c, 0)) > 0}
    extra_consumed = {int(c): init_extra.get(c, 0) - int(st.extra.get(c, 0))
                      for c in init_extra
                      if init_extra.get(c, 0) - int(st.extra.get(c, 0)) > 0}
    followups = [{"type": a.get("type"), "cid": a.get("cid"),
                  "eid": a.get("eid"), "kind": a.get("kind")}
                 for a in (cap.get("actions") or ())]
    interaction = list(cap.get("terminal") or ())
    items = ([("term", t.get("cid"), t.get("eid")) + tuple()
              for t in (cap.get("terminal") or ())]
             + [("extra", x.get("cid")) for x in (cap.get("extra") or ())]
             + [("act", a.get("type"), a.get("cid"), a.get("eid"))
                for a in (cap.get("actions") or ())]
             + [("field", f.get("cid"), f.get("reason"))
                for f in (cap.get("field_power") or ())]
             + ([("extra_normal",)] if cap.get("extra_normal") else []))
    retained_interaction = [h["cid"] for h in hand
                            if _hand_interacts(h["cid"])]
    grind = [x["cid"] for x in st.grave + st.removed
             if x.get("cid", 0) > 0 and _grave_usable(x["cid"])]
    trunc = res.get("truncated") or {}
    search = "budget_exhausted" if trunc.get("budget") else (
        "depth_exhausted" if trunc.get("depth") else "complete")
    return {
        "depth": rec["depth"], "stochastic": bool(rec["path_stochastic"]),
        "remaining_hand": hand,
        "used_initial_entities": used_initial,
        "remaining_usable_hand": usable,
        "field": field, "grave": grave,
        "szone": [x["cid"] for x in st.szone if x.get("cid", 0) > 0],
        "szone_count": len(st.szone),
        "removed": [x["cid"] for x in st.removed if x.get("cid", 0) > 0],
        "followup_actions": followups,
        "normal_slots": int(_normal_slots(st)),
        "deck_consumed": deck_consumed,
        "extra_consumed": extra_consumed,
        "locks": sorted({lk.get("kind") for lk in st.locks}),
        "pending": len(st.pending or ()),
        "interaction": interaction,
        "interaction_count": len(interaction),
        "retained_handtraps": retained_interaction,
        "retained_handtrap_count": len(retained_interaction),
        "grind_resources": grind,
        "cap_items": sorted(repr(x) for x in items),
        "cap_count": cap["cap_count"],
        "actions_count": len(followups),
        "field_count": len(field),
        "hand_count": len(hand),
        "usable_hand_count": len(usable),
        "deck_total": sum(st.deck.values()),
        "grave_empty": not grave,
        "field_empty": not field,
        "extra_count_left": sum(st.extra.values()),
        "evidence_level": "V0",
        "search_completeness": search,
        "status": ST.from_search(res, abstract_positive=bool(
            rec["capability"]["effective"] and not rec["path_stochastic"])),
    }


def capability_set(res, start_state):
    from experiments.circular_v2.r231 import canon
    init_hand = [{"uid": x["uid"], "cid": x["cid"]}
                 for x in start_state.hand if x.get("cid", 0) > 0]
    init_deck = dict(start_state.deck)
    init_extra = dict(start_state.extra)
    best, order = {}, []
    for r in res.get("records") or ():
        sig = canon.canon_sig(r["state"])
        if sig in best and best[sig]["depth"] <= r["depth"]:
            continue
        if sig not in best:
            order.append(sig)
        best[sig] = r
    return [outcome(best[s], init_hand, init_deck, init_extra, res)
            for s in order]
