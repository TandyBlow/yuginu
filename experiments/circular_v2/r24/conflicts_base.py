"""Shared helpers and schema for the 15-type resource-conflict analysis."""
from experiments.circular_v2.r23 import identity as ID
from experiments.circular_v2.r231 import patches

TYPES = (
    "normal_summon_contention", "extra_normal_contention", "hopt_contention",
    "deck_search_target_exhaustion", "deck_ss_target_exhaustion",
    "grave_target_contention", "extra_deck_monster_contention",
    "same_entity_repeated_as_material", "zone_occupation",
    "empty_field_condition_conflict", "attribute_race_lock_conflict",
    "extra_deck_restriction_conflict", "activation_order_conflict",
    "insufficient_hand_cost", "specific_identity_cost_insufficiency",
    "same_card_as_cost_and_retained_resource",
)
ID_KEYS = ("type_groups", "race_groups", "attr_groups", "setcards", "codes",
           "not_codes", "level_min", "level_max", "level_eq")


def match(cid, f):
    if not f:
        return True
    try:
        return ID.match_filter(ID.identity(int(cid)), f)
    except Exception:
        return True


def ae(a, s=None):
    cid = int(a.get("cid") or 0)
    return {"type": a.get("type"), "cid": cid,
            "name": ID.name(cid) if cid > 0 else None,
            "eid": (s or {}).get("eid") or a.get("eid"),
            "uid": a.get("inst_uid")}


def supply_targets(state, sup):
    f = sup.get("filter") or {}
    zones = sup.get("zones") or ["deck"]
    n = 0
    if "deck" in zones:
        n += sum(int(c) for cid, c in state.deck.items() if match(cid, f))
    if "hand" in zones:
        n += sum(1 for x in state.hand if match(x.get("cid"), f))
    if "grave" in zones:
        n += sum(1 for x in state.grave if match(x.get("cid"), f))
    return n


def hand_pool(state, src_uid):
    return [x for x in state.hand
            if src_uid is None or x.get("uid") != src_uid]


def conflict(ctype, ents, acts, resource, reorder=None, alt=None,
             genuine=None, budget=False, evidence=None):
    return {"type": ctype, "entities": ents, "actions": acts,
            "contested_resource": resource,
            "avoidable_by_reorder": reorder, "alternative_action": alt,
            "genuine_incompatibility": genuine,
            "budget_limited": bool(budget), "evidence": evidence or {}}


def act_key(a):
    return (a.get("type"), int(a.get("cid") or 0),
            str((a.get("eff") or {}).get("eid") or a.get("eid") or ""),
            str(a.get("zone") or a.get("to_zone") or ""))


def is_ns_starter(a, s):
    if s["type"] != "normal_summon":
        return False
    try:
        cs = patches._semantics(int(a.get("cid") or 0))
    except Exception:
        return False
    return any(e.get("trigger_like") and "SUMMON_SUCCESS" in
               (e.get("trigger_events") or ())
               for e in cs.get("effects") or ())


def starter_like(a, s):
    t = s["type"]
    if t in ("normal_summon", "tribute_summon"):
        return t == "tribute_summon" or is_ns_starter(a, s)
    if t == "extra_summon":
        return True
    if t in ("activate", "trigger"):
        kinds = {p.get("kind") for p in s["production"]}
        return bool(kinds & {"self_summon", "summon", "search", "to_hand",
                             "extra_normal_summon", "tokens"})
    return False


def consumes_ns(s):
    return s["type"] == "normal_summon" or any(
        c.get("kind") == "normal_summon_slot" for c in s["costs"])


def by_type(cs):
    d = {}
    for c in cs:
        d[c["type"]] = d.get(c["type"], 0) + 1
    return d
