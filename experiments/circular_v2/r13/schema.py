"""Compile V2 effect JSON into a generic normalized effect profile."""
from .schema_parts import (
    ACTIVE_KINDS, TRIGGER_KINDS, QUICK_KINDS, IGNITION_KINDS,
    TARGET_CALLS, TYPE_MONSTER, TYPE_SPELL, TYPE_TRAP, EXTRA_MASK,
    HANDLED_REQ, norm_type, is_extra, level_of, _zones, _exists,
    _is_targeting, _req_event)


def profile(ctx, card_id, effect_id):
    """Return a normalized profile dict for one effect, or None."""
    eff = ctx.effect(card_id, effect_id)
    if not eff:
        return None
    meta = ctx.meta(card_id)
    prof = {
        "card": int(card_id), "effect": effect_id,
        "card_name": meta.get("name"), "card_type": norm_type(meta),
        "is_extra": is_extra(meta), "level": level_of(meta),
        "type_bits": int(meta.get("type", 0)),
        "kind": eff.get("kind"), "mandatory": bool(eff.get("mandatory")),
        "active": eff.get("kind") in ACTIVE_KINDS,
        "trigger": eff.get("kind") in TRIGGER_KINDS,
        "quick": eff.get("kind") in QUICK_KINDS,
        "ignition": eff.get("kind") in IGNITION_KINDS,
        "events": [], "events_any": [], "targets": [], "exists": [],
        "zone": [], "trap_ready": None, "costs": [],
        "chain_target_self": False, "chain_slots": [],
        "reason_types": [], "reason_active_types": [],
        "other_reqs": [], "provisions": {
            "events": [], "ops": [], "caps": [], "props": [],
            "restrictions": [], "passive": []},
        "spans": [], "rules": [], "event_spans": {},
    }
    for r in eff.get("requirements") or ():
        k = r.get("kind")
        if r.get("span") is not None:
            prof["spans"].append(r.get("span"))
        if r.get("rule"):
            prof["rules"].append(r.get("rule"))
        if k in ("event", "event_any"):
            item = _req_event(r)
            (prof["events"] if k == "event" else prof["events_any"]).append(
                item)
            if r.get("span") is not None:
                prof["event_spans"][ev_key(item)] = {
                    "span": r.get("span"), "rule": r.get("rule")}
        elif k == "exists_card":
            item = _exists(r)
            if _is_targeting(r):
                prof["targets"].append(item)
            else:
                prof["exists"].append(item)
        elif k == "self_location":
            prof["zone"].extend(_zones(r.get("locations")))
        elif k == "trap_ready":
            prof["trap_ready"] = bool(r.get("needs_prior_turn", True))
        elif k == "cost":
            prof["costs"].append({
                "cost": r.get("cost"), "target": r.get("target") or [],
                "span": r.get("span"), "rule": r.get("rule"),
                "self_card": any(bool(c.get("self_card"))
                                 for c in (r.get("target") or ())
                                 if isinstance(c, dict))})
        elif k == "chain_info":
            params = r.get("params") or {}
            slots = params.get("slots") or r.get("slots") or []
            prof["chain_slots"].extend(slots)
            if "CHAININFO_TARGET_CARDS" in slots:
                prof["chain_target_self"] = True
            else:
                prof["other_reqs"].append({"kind": k, "params": params,
                                           "span": r.get("span")})
        elif k == "event_reason":
            pred = r.get("pred")
            vals = r.get("values") or r.get("flags") or []
            if pred == "reason_types":
                prof["reason_types"].extend(vals)
            elif pred == "reason_active_types":
                prof["reason_active_types"].extend(vals)
            else:
                prof["other_reqs"].append({"kind": k, "pred": pred,
                                           "values": vals,
                                           "span": r.get("span")})
        elif k not in HANDLED_REQ:
            prof["other_reqs"].append({
                "kind": k, "params": r.get("params"), "span": r.get("span"),
                "rule": r.get("rule"),
                "values": r.get("values") or r.get("pred")})
    for p in eff.get("provisions") or ():
        k = p.get("kind")
        item = dict(p)
        if p.get("span") is not None:
            prof["spans"].append(p.get("span"))
        if p.get("rule"):
            prof["rules"].append(p.get("rule"))
        if k == "event":
            prof["provisions"]["events"].append(item)
        elif k == "op":
            prof["provisions"]["ops"].append(item)
        elif k == "capability":
            prof["provisions"]["caps"].append(item)
        elif k == "property":
            prof["provisions"]["props"].append(item)
        elif k == "restriction":
            prof["provisions"]["restrictions"].append(item)
        elif k == "passive_effect":
            prof["provisions"]["passive"].append(item)
    prof["zone"] = sorted(set(prof["zone"]))
    prof["spans"] = sorted(set(x for x in prof["spans"] if x is not None))
    prof["rules"] = sorted(set(prof["rules"]))
    return prof


def ev_key(ev):
    return "%s:%s" % ("|".join(ev.get("events") or ()), ev.get("actor"))


def has_unverified(prof):
    return bool(prof.get("other_reqs"))


def caps(prof, name):
    return [c for c in prof["provisions"]["caps"] if c.get("name") == name]


def ops(prof, op=None):
    out = prof["provisions"]["ops"]
    return [o for o in out if op is None or o.get("op") == op]


def prov_events(prof, event=None):
    out = prof["provisions"]["events"]
    return [e for e in out if event is None or e.get("event") == event]


def card_can_be_activated_from(prof):
    """Zones from which this card's effect may be activated (normalized)."""
    z = list(prof.get("zone") or ())
    if prof["card_type"] == "spell" and "HAND" not in z:
        z.append("HAND")
    if prof["card_type"] == "monster" and "MZONE" not in z:
        z.append("MZONE")
    if prof["card_type"] == "trap" and "SZONE" not in z:
        z.append("SZONE")
    return sorted(set(z))


def describe(prof):
    return {
        "card": prof["card"], "effect": prof["effect"],
        "card_name": prof["card_name"], "kind": prof["kind"],
        "mandatory": prof["mandatory"],
        "events": [ev_key(e) for e in prof["events"]] +
                  [ev_key(e) for e in prof["events_any"]],
        "targets": len(prof["targets"]), "exists": len(prof["exists"]),
        "chain_target_self": prof["chain_target_self"],
        "reason_types": prof["reason_types"],
        "reason_active_types": prof["reason_active_types"],
        "costs": [c.get("cost") for c in prof["costs"]],
        "provisions": {k: len(v) for k, v in prof["provisions"].items()},
        "unverified": [o.get("kind") for o in prof["other_reqs"]],
    }
