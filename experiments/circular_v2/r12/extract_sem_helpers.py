"""Semantic helper functions for V2 effect extraction."""



_OPPOSITE = {"self": "opponent", "opponent": "self"}

_NEG_EVENTS = ("EVENT_SUMMON_NEGATED", "EVENT_SPSUMMON_NEGATED",

               "EVENT_FLIP_SUMMON_NEGATED")

_CHAIN_EVENTS = ("EVENT_CHAIN_NEGATED", "EVENT_CHAIN_DISABLED")

_PASSIVE_CAPS = {
    "EFFECT_TRAP_ACT_IN_SET_TURN": ("trap_same_turn", "player"),
    "EFFECT_TRAP_ACT_IN_HAND": ("trap_from_hand", "self"),
    "EFFECT_EXTRA_SUMMON_COUNT": ("extra_normal_summon", "player"),
    "EFFECT_SPSUMMON_PROC": ("self_special_summon", "self"),
    "EFFECT_ADD_ATTRIBUTE": ("attribute_change", "self"),
    "EFFECT_ADD_RACE": ("race_change", "self"),
    "EFFECT_UPDATE_LEVEL": ("level_change", "self"),
    "EFFECT_CANNOT_DISABLE_SUMMON": ("unnegatable_summon", "self"),
    "EFFECT_CANNOT_DISABLE_SPSUMMON": ("unnegatable_summon", "self"),
    "EFFECT_DISABLE": ("disable_card", "self"),
    "EFFECT_DISABLE_EFFECT": ("disable_effect", "self"),
    "EFFECT_DISABLE_CHAIN": ("disable_chain", "self"),
    "EFFECT_UNRELEASABLE_SUM": ("restrict_release", "self"),
    "EFFECT_UNRELEASABLE_NONSUM": ("restrict_release", "self"),
    "EFFECT_CANNOT_SUMMON": ("restrict_summon", "self"),
    "EFFECT_CANNOT_SPECIAL_SUMMON": ("restrict_special_summon", "self"),
    "EFFECT_CANNOT_ACTIVATE": ("restrict_activate", "self"),
    "EFFECT_CANNOT_FLIP_SUMMON": ("restrict_flip_summon", "self"),
}



def _self_locations(eff, meta, cond_analysis, ctx):
    if eff.get("ranges"):
        return list(eff["ranges"])
    locs = []
    cond = cond_analysis or {}
    for c in cond.get("constraints") or ():
        if c.get("self_card") and c.get("locations"):
            locs.extend(c["locations"])
    if locs:
        return sorted(set(locs))
    kind, typ = eff.get("kind"), int(meta.get("type", 0))
    if kind == "activate":
        if typ & 0x80000:
            return ["LOCATION_FZONE"]
        if typ & 0x4:
            return ["LOCATION_SZONE"]
        return ["LOCATION_SZONE"]
    if kind in ("ignition", "trigger_optional", "trigger_forced",
                "quick", "quick_forced"):
        return ["LOCATION_MZONE"]
    if kind in ("continuous", "field", "single"):
        return ["LOCATION_SZONE"] if (typ & 0xC) else ["LOCATION_MZONE"]
    return []



def _actor(event, preds, custom_direct=False):
    checks = [p for p in preds if p.get("pred") == "event_actor"]
    rels = []
    for p in checks:
        rel, subj = p.get("relation"), p.get("subject")
        if rel not in ("self", "opponent"):
            continue
        if custom_direct or event in _NEG_EVENTS:
            rels.append(rel)
        elif event in _CHAIN_EVENTS:
            rels.append(_OPPOSITE[rel] if subj == "rp" else rel)
        else:
            rels.append(rel)
    if not rels:
        return "any", checks
    if len(set(rels)) == 1:
        return rels[0], checks
    return "any", checks



def _build_custom_map(analyses, effects):
    cmap = {}
    for eff, an in zip(effects, analyses):
        op = an.get("operation") or {}
        for o in op.get("ops") or ():
            if o.get("op") != "raise_event":
                continue
            ev = o.get("event") or ""
            if not ev.startswith("EVENT_CUSTOM"):
                continue
            src = next((c for c in (eff.get("event_codes") or ())
                        if c.startswith("EVENT_")), None)
            cmap[ev] = {
                "source": src or "EVENT_CHAIN_NEGATED",
                "actor_slot": o.get("actor_slot"),
                "raiser_effect": eff.get("effect_id"),
                "span": o.get("span"),
            }
    return cmap



def _mandatory_for(eff, op_analysis):
    m = eff.get("mandatory")
    if m is not None:
        return m
    if eff.get("kind") in ("continuous", "field", "single"):
        choices = (op_analysis or {}).get("choices") or ()
        return len(choices) == 0
    return False



def _exists_req(c, role, rule):
    return {
        "kind": "exists_card",
        "owner": c.get("owner") or "unknown",
        "locations": c.get("locations") or [],
        "filter": c.get("filter") or {},
        "min_count": c.get("min_count"),
        "negated": bool(c.get("negated")),
        "self_card": bool(c.get("self_card")),
        "count_check": bool(c.get("count_check")),
        "call": c.get("call"),
        "span": c.get("span"),
        "role": role, "rule": rule,
    }



def _trigger_requirements(eff, role_c, cmap, reqs, unres):
    preds = role_c.get("predicates") or []
    events = [c for c in (eff.get("event_codes") or ())
              if isinstance(c, str) and c.startswith("EVENT_")]
    preds = role_c.get("predicates") or []
    triggers = []
    for ev in events:
        if "PHASE_" in ev and ev.startswith("EVENT_PHASE"):
            import re as _re
            reqs.append({"kind": "phase",
                         "phases": _re.findall(r"PHASE_[A-Z0-9_]+", ev),
                         "role": "trigger", "rule": "v2:phase_code"})
            continue
        cm = cmap.get(ev)
        underlying = cm["source"] if cm else ev
        actor, checks = _actor(underlying, preds,
                               custom_direct=bool(cm and cm.get("actor_slot")))
        triggers.append({
            "kind": "event", "event": underlying,
            "raw_event": ev if cm else None, "actor": actor,
            "actor_checks": checks, "role": "trigger",
            "rule": "v2:setcode+condition_actor"
                    + (":custom_event" if cm else ""),
            "via_custom": cm,
        })
    if len(triggers) == 1:
        reqs.extend(triggers)
    elif len(triggers) > 1:
        reqs.append({"kind": "event_any", "events": [t["event"] for t in triggers],
                     "items": triggers, "role": "trigger",
                     "rule": "v2:setcode_multi_or"})
    if role_c.get("missing"):
        unres.append({"code": "missing_condition",
                      "detail": role_c.get("ref")})
    return preds


