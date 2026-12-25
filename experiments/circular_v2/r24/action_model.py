"""Structured action model: preconditions, requirements, costs, production,
restrictions, triggers, provenance and timing."""
from experiments.circular_v2.r23 import identity as ID
from experiments.circular_v2.r231 import patches

from . import resources as RS
from . import transition as TR


def _lock_summary(lk):
    return {"kind": lk.get("kind"), "code": lk.get("code"),
            "fn_name": lk.get("fn_name"), "card": lk.get("card"),
            "effect": lk.get("effect"), "turn": lk.get("turn"),
            "serial": lk.get("serial"),
            "target_range": lk.get("target_range"),
            "resolved_on_action": bool(lk.get("resolved_on_action"))}


def _cond_summary(c):
    return {k: v for k, v in c.items() if k in (
        "kind", "phases", "min_count", "event", "filter")}


def _uid_cid(state, uid):
    from experiments.circular_v2.r23 import state as ST
    _, inst = ST.find_inst(state, uid)
    return int(inst["cid"]) if inst is not None else None


def describe(state, act):
    """Return the per-action structured resource description."""
    t = act.get("type")
    cid = int(act.get("cid") or 0)
    eff = act.get("eff") or {}
    spec = {
        "type": t, "cid": cid, "name": ID.name(cid) if cid > 0 else None,
        "eid": eff.get("eid") or act.get("eid"),
        "zone": act.get("zone") or act.get("to_zone"),
        "source_uid": act.get("inst_uid"),
        "entities": [], "preconditions": [], "requirements": [],
        "costs": [], "production": [], "restrictions": [],
        "triggers": [], "provenance": {}, "timing": [],
        "resource_types": [], "random": False,
    }
    if t in ("normal_summon", "tribute_summon"):
        spec["entities"] = [act.get("inst_uid")] + list(act.get("uids") or ())
        spec["preconditions"] = ["monster_in_hand", "level_rule"]
        spec["requirements"] = [
            {"type": "state_condition", "kind": "normal_slot",
             "mutually_exclusive": True, "capacity": 1},
            {"type": "state_condition", "kind": "free_mzone",
             "mutually_exclusive": True, "capacity": 5},
        ]
        spec["costs"] = [{"type": "consumable", "kind": "normal_summon_slot",
                          "amount": 1}]
        if t == "tribute_summon":
            spec["costs"].append(
                {"type": "consumable", "kind": "tribute",
                 "uids": list(act.get("uids") or ()),
                 "cids": [_uid_cid(state, u) for u in act.get("uids") or ()]})
        spec["production"] = [
            {"type": "convertible", "kind": "hand_to_field",
             "uid": act.get("inst_uid"), "cid": cid},
            {"type": "potential", "kind": "summon_trigger_events",
             "events": ["SUMMON_SUCCESS"]},
        ]
        spec["timing"] = ["main_phase", "normal_slot_once_per_turn"]
        spec["provenance"] = {"source_uid": act.get("inst_uid"),
                              "source_cid": cid, "origin": "hand"}
        spec["random"] = False
    elif t == "extra_summon":
        mats = []
        for u in act.get("uids") or ():
            mats.append({"uid": u, "cid": _uid_cid(state, u)})
        spec["entities"] = list(act.get("uids") or ())
        spec["preconditions"] = ["material_match", "extra_deck_copy"]
        spec["requirements"] = [
            {"type": "state_condition", "kind": "free_mzone",
             "mutually_exclusive": True, "capacity": 5},
        ]
        spec["costs"] = [
            {"type": "consumable", "kind": "materials", "entities": mats},
            {"type": "consumable", "kind": "extra_deck_copy", "cid": cid,
             "mutually_exclusive": True},
        ]
        spec["production"] = [
            {"type": "convertible", "kind": "extra_monster_on_field",
             "cid": cid},
            {"type": "potential", "kind": "material_and_summon_events",
             "events": ["SPSUMMON_SUCCESS", "TO_GRAVE"]},
        ]
        cs = patches._semantics(cid)
        for e in cs.get("effects") or ():
            if e.get("passive") or e.get("kind") in ("field", "continuous"):
                for lk in e.get("locks") or ():
                    spec["restrictions"].append(_lock_summary(lk))
        spec["timing"] = ["main_phase", "extra_deck_count"]
        spec["provenance"] = {"source_cid": cid, "origin": "extra",
                              "materials": mats}
    elif t == "set_trap":
        spec["entities"] = [act.get("inst_uid")]
        spec["preconditions"] = ["trap_in_hand"]
        spec["requirements"] = [{"type": "state_condition",
                                 "kind": "free_szone",
                                 "mutually_exclusive": True, "capacity": 5}]
        spec["production"] = [{"type": "convertible", "kind": "set_trap",
                               "uid": act.get("inst_uid"), "cid": cid},
                              {"type": "timing", "kind": "trap_ready_next"}]
        spec["timing"] = ["main_phase", "set_turn_not_ready",
                          "ready_after_turn"]
        spec["provenance"] = {"source_uid": act.get("inst_uid"),
                              "source_cid": cid, "origin": "hand"}
    elif t == "activate_place":
        fl = ID.identity(cid)["flags"]
        spec["entities"] = [act.get("inst_uid")]
        spec["production"] = [{"type": "convertible",
                               "kind": "field_spell_or_continuous",
                               "cid": cid}]
        spec["timing"] = ["main_phase"]
        spec["provenance"] = {"source_uid": act.get("inst_uid"),
                              "source_cid": cid, "origin": "hand"}
    elif t in ("activate", "trigger"):
        spec["preconditions"] = [_cond_summary(c)
                                 for c in (eff.get("conditions") or ())]
        for d in eff.get("demands") or ():
            r = RS.demand_resource(d)
            (spec["costs"] if r.get("consume") else
             spec["requirements"]).append(r)
        for s in eff.get("supplies") or ():
            r = RS.supply_resource(s)
            spec["production"].append(r)
            if r.get("random"):
                spec["random"] = True
        for lk in eff.get("locks") or ():
            spec["restrictions"].append(_lock_summary(lk))
        spec["triggers"] = list(eff.get("trigger_events") or ())
        if act.get("event_type"):
            spec["triggers"] = [act["event_type"]] + spec["triggers"]
        if eff.get("trigger_like"):
            spec["timing"].append("trigger_" + str(
                act.get("pending", {}).get("event_type") or "event"))
        if eff.get("kind") == "quick":
            spec["timing"].append("quick")
        if eff.get("needs_prior_set"):
            spec["timing"].append("needs_prior_set")
        if spec["zone"] == "grave":
            spec["timing"].append("grave_effect")
        spec["provenance"] = {
            "source_uid": act.get("inst_uid"), "source_cid": cid,
            "origin_zone": spec["zone"],
            "hopt": eff.get("hopt_key"),
            "target_filters": [RS.filter_summary(d.get("filter"))
                               for d in eff.get("demands") or ()
                               if d.get("filter")],
        }
    elif t == "skip_pending":
        spec["preconditions"] = ["decline_optional_trigger"]
    else:
        spec["provenance"] = {"raw_type": t}
    types = []
    for r in (spec["requirements"] + spec["costs"] + spec["production"]):
        rt = r.get("type")
        if rt and rt not in types:
            types.append(rt)
    for r in spec["requirements"] + spec["costs"]:
        if r.get("mutually_exclusive") and "mutually_exclusive" not in types:
            types.append("mutually_exclusive")
    spec["resource_types"] = types
    return spec


def describe_trace(record, state_at_step=None):
    out = []
    for i, st in enumerate(record.get("trace") or ()):
        stobj = st.get("state")
        if stobj is None:
            out.append({"i": i, "action": st.get("action")})
            continue
        # describe the action was already summarized; richer detail stored
        out.append({"i": i, "action": st.get("action"),
                    "diff": st.get("diff")})
    return out
