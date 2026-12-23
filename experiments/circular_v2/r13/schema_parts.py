"""Compile V2 effect JSON into a generic profile used by the R13 planner.

Every derived field keeps the originating V2 requirement/provision so that
plans can be traced back to Lua/V2 nodes (span/rule).
"""

ACTIVE_KINDS = {"activate", "ignition", "trigger_optional", "trigger_forced",
                "quick", "quick_forced"}
TRIGGER_KINDS = {"trigger_optional", "trigger_forced"}
QUICK_KINDS = {"quick", "quick_forced"}
IGNITION_KINDS = {"ignition"}
TARGET_CALLS = {"SelectTarget", "IsExistingTarget"}

TYPE_MONSTER = 0x1
TYPE_SPELL = 0x2
TYPE_TRAP = 0x4
EXTRA_MASK = 0x40 | 0x2000 | 0x800000 | 0x4000000

HANDLED_REQ = {"event", "event_any", "exists_card", "self_location",
               "trap_ready", "cost", "chain_info", "event_reason"}


def norm_type(meta):
    t = int(meta.get("type", 0))
    if t & TYPE_MONSTER:
        return "monster"
    if t & TYPE_SPELL:
        return "spell"
    if t & TYPE_TRAP:
        return "trap"
    return "other"


def is_extra(meta):
    return bool(int(meta.get("type", 0)) & EXTRA_MASK)


def level_of(meta):
    raw = int(meta.get("level_raw", 0))
    return raw & 0xFF if int(meta.get("type", 0)) & 0x1000000 else raw


def _zones(locs):
    return [str(x).replace("LOCATION_", "") for x in (locs or ())]


def _exists(r):
    return {"owner": r.get("owner"), "locations": _zones(r.get("locations")),
            "filter": r.get("filter") or {}, "negated": bool(r.get("negated")),
            "min_count": r.get("min_count"), "role": r.get("role"),
            "call": r.get("call"), "self_card": bool(r.get("self_card")),
            "span": r.get("span"), "rule": r.get("rule")}


def _is_targeting(r):
    if r.get("kind") != "exists_card":
        return False
    if r.get("role") != "target_select":
        return False
    return r.get("call") in TARGET_CALLS


def _req_event(r):
    evs = [r.get("event")] if r.get("kind") == "event" else list(
        r.get("events") or ())
    return {"kind": r.get("kind"), "events": evs,
            "actor": r.get("actor") or "any", "span": r.get("span"),
            "rule": r.get("rule"), "via_custom": r.get("via_custom")}


