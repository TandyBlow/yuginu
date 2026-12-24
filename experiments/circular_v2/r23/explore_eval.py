"""Effectiveness predicates and transition summaries for exploration."""
from . import actions as AC
from . import demands as DM
from . import effect_parse as EP
from . import extra as EX
from .state import find_inst


RESOURCE_KINDS = {"self_summon", "summon", "search", "to_hand",
                  "send_to_grave", "tokens", "extra_normal_summon",
                  "place_field"}


def eff_has_resource(eff):
    return any(s.get("kind") in RESOURCE_KINDS
               for s in eff.get("supplies") or ())


def _resource_actions(acts):
    out = []
    for a in acts:
        if a.get("type") in ("activate", "trigger"):
            if eff_has_resource(a.get("eff") or {}):
                out.append(a)
    return out


def _diff(st, s2):
    def uids(state, zone):
        return {x["uid"]: x["cid"] for x in getattr(state, zone)}
    diff = {}
    for z, label in (("hand", "hand_added"), ("mzone", "field_added"),
                     ("emz", "field_added"), ("grave", "grave_added"),
                     ("removed", "removed_added"), ("szone", "szone_added")):
        before = uids(st, z)
        after = [x["cid"] for x in getattr(s2, z)
                 if x["uid"] not in before]
        if after:
            diff.setdefault(label, []).extend(sorted(after))
    return diff


def _summary(act):
    t = act.get("type")
    if t in ("normal_summon", "set_trap"):
        return {"type": t, "cid": act.get("cid")}
    if t == "activate":
        return {"type": t, "cid": act.get("cid"), "eid": act.get("eid")}
    if t == "trigger":
        return {"type": t, "cid": act.get("cid"), "eid": act.get("eid")}
    if t == "extra_summon":
        return {"type": t, "cid": act.get("cid"),
                "materials": act.get("uids")}
    return {"type": t}


def can_extra_summon(state, resource_only=True):
    for cid, n in state.extra.items():
        if n <= 0:
            continue
        cs = EP.card_semantics(cid)
        if not cs.get("materials") or not cs["materials"].get("parts"):
            continue
        if not DM.summon_allowed(state, cs["identity"], "extra"):
            continue
        sets = EX.material_sets(state, cid, cs["materials"], limit=3)
        if not sets:
            continue
        if not resource_only:
            return True
        if any(len(s) >= 2 for s in sets):
            return True
        if any(eff_has_resource(e) or e.get("trigger_like")
               for e in cs["effects"]):
            return True
    return False


def _pending_feasible(state):
    for p in state.pending or ():
        z, inst = find_inst(state, p.get("inst_uid"))
        if inst is None:
            continue
        eff = next((e for e in EP.card_semantics(inst["cid"])["effects"]
                    if e.get("eid") == p.get("eid")), None)
        if eff is None:
            continue
        hk = eff.get("hopt_key")
        if hk and hk in state.hopt:
            continue
        if not eff_has_resource(eff):
            continue
        if DM.conditions_ok(state, eff) and DM.demands_feasible(
                state, eff, inst) and DM.supplies_feasible(state, eff, inst):
            return True
    return False


def _fetched_usable(state, fetched_uids, pre_src=None):
    if not fetched_uids:
        return False
    if pre_src is not None:
        src_uids = set(pre_src)
    else:
        acts = _resource_actions(AC.enumerate_actions(state))
        src_uids = {a.get("inst_uid") for a in acts
                    if a.get("inst_uid") is not None}
    for uid in fetched_uids:
        z, inst = find_inst(state, uid)
        if inst is None:
            continue
        if uid in src_uids:
            return True
        f = inst["ident"]["flags"]
        if f.get("monster") and not f.get("extra_deck") and \
                1 <= (inst["ident"].get("level") or 0) <= 4 and \
                AC.normal_slots_with_static(state) > 0 and \
                len(state.mzone) < 5:
            # summoning it creates a body; counts if a trigger or extra
            # deck conversion follows
            cs = EP.card_semantics(inst["cid"])
            if any(e.get("trigger_like") and e.get("trigger_subject_self")
                   and e.get("trigger_events") and eff_has_resource(e)
                   for e in cs["effects"]):
                return True
            tmp = state.clone()
            hz, hi = find_inst(tmp, uid)
            if hi is not None and hz == "hand":
                tmp.hand = [x for x in tmp.hand if x["uid"] != uid]
                hi["faceup"] = True
                tmp.mzone.append(hi)
                if can_extra_summon(tmp):
                    return True
    return False


def _extra_inst_effective(state, usable_uids):
    cids = state.flags.get("extra_summoned") or []
    out = []
    for z in ("mzone", "emz"):
        for inst in getattr(state, z):
            if not inst.get("origin_extra"):
                continue
            if inst["cid"] not in cids:
                continue
            if inst.get("mat_count", 0) >= 2 or inst["uid"] in usable_uids:
                out.append(inst["cid"])
    return out


def evaluate_effective(state, baseline=None):
    ev = []
    pending = _pending_feasible(state)
    if pending:
        ev.append({"evidence": "pending_trigger"})
    extra_eff = _extra_inst_effective(state, set())
    if extra_eff:
        ev.append({"evidence": "extra_deck_resource", "cids": extra_eff})
    # merged fetched/sent cards are only usable if a follow-up action exists
    tracked = list(state.flags.get("fetched") or []) + \
        list(state.flags.get("deck_sent") or [])
    if tracked:
        acts = _resource_actions(AC.enumerate_actions(state)) \
            if not state.pending else []
        src_uids = {a.get("inst_uid") for a in acts
                    if a.get("inst_uid") is not None}
        if _fetched_usable(state, tracked, src_uids):
            ev.append({"evidence": "card_usable",
                       "uids": tracked})
        extra_eff2 = _extra_inst_effective(state, src_uids)
        if extra_eff2:
            ev.append({"evidence": "extra_deck_resource",
                       "cids": extra_eff2})
    if can_extra_summon(state) and len(state.mzone) + len(state.emz) >= 2:
        ev.append({"evidence": "board_converts_to_extra"})
    return ev
