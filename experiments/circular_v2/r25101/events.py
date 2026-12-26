"""Normalized event representation for R25.10.1 (P4).

Legacy r2510 event dicts are extended in place with a stable tuple-like
schema so triggers and route analyses can query structured fields.
"""
from experiments.circular_v2.r25101 import paths as P

FIELDS = ("event_type", "affected_entities", "previous_locations",
          "current_locations", "reason", "reason_effect", "reason_player",
          "controller", "owner", "source_entity", "turn", "phase",
          "chain_id", "sequence", "timing")

REASON_MAP = {True: "EFFECT", False: "COST"}
TIMING_DEFAULT = "trigger_window"


def _reason(ev):
    if ev.get("discard"):
        return "DISCARD_EFFECT" if ev.get("by_effect") else "DISCARD_COST"
    if ev.get("material"):
        return "MATERIAL"
    if ev.get("by_effect"):
        return "EFFECT"
    return "GAME_MECHANIC"


def normalize_event(ev, st=None, seq=0, chain_id=0, timing=TIMING_DEFAULT):
    if not isinstance(ev, dict):
        return ev
    kind = ev.get("kind") or ev.get("event_type")
    cid = ev.get("cid")
    out = dict(ev)
    out.setdefault("event_type", kind)
    out.setdefault("affected_entities", [int(cid)] if cid is not None else [])
    out.setdefault("previous_locations",
                   [ev["from_zone"]] if ev.get("from_zone") else [])
    out.setdefault("current_locations",
                   [ev["to_zone"]] if ev.get("to_zone") else [])
    out.setdefault("reason", _reason(ev))
    out.setdefault("reason_effect", ev.get("source_cid"))
    out.setdefault("reason_player", ev.get("controller") or "self")
    out.setdefault("controller", ev.get("controller") or "self")
    out.setdefault("owner", ev.get("owner") or "self")
    out.setdefault("source_entity", ev.get("source_cid"))
    out.setdefault("turn", int((st or {}).get("turn", 1)))
    out.setdefault("phase", (st or {}).get("phase", "MAIN1"))
    out.setdefault("chain_id", int(chain_id))
    out.setdefault("sequence", int(seq))
    out.setdefault("timing", timing)
    out["_seq"] = int(seq)
    return out


def normalize_state_events(st, start=0):
    evs = st.get("events") or []
    base = st.setdefault("flags", {}).setdefault("event_seq", 0)
    for i in range(start, len(evs)):
        evs[i] = normalize_event(evs[i], st, seq=base + (i - start))
    st["flags"]["event_seq"] = base + max(0, len(evs) - start)
    return evs[start:]


def event_tuple(ev):
    return tuple(
        tuple(ev.get(f)) if isinstance(ev.get(f), list)
        else (ev.get(f) if not isinstance(ev.get(f), dict)
              else tuple(sorted(ev.get(f).items())))
        for f in FIELDS)


def is_discard(ev):
    return bool(ev.get("discard") or ev.get("reason") == "DISCARD_EFFECT"
                or ev.get("reason") == "DISCARD_COST")


def is_effect_discard(ev):
    return bool(ev.get("discard") and ev.get("by_effect"))


def is_cost_discard(ev):
    return bool(ev.get("discard") and ev.get("by_effect") is False)


def is_material(ev):
    return bool(ev.get("material") or ev.get("reason") == "MATERIAL")


def event_summary(st, start=0):
    out = []
    for ev in (st.get("events") or [])[start:]:
        out.append({k: ev.get(k) for k in FIELDS})
    return out


def location_of_event(ev, key):
    vals = ev.get(key) or []
    return vals[0] if vals else None
