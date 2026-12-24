"""Collect and match trigger effects after local events."""
from . import effect_parse as EP
from . import identity as ID
from .state import find_inst

_SRC_ZONES = ("hand", "mzone", "emz", "szone", "fzone", "pzone", "grave",
              "removed")


def _event_types(eff):
    return set(eff.get("trigger_events") or ())


def match_subject(inst, eff, ev):
    suid = ev.get("subject_uid")
    scid = ev.get("subject_cid")
    sident = ev.get("subject_ident")
    if eff.get("trigger_subject_self"):
        return suid is not None and suid == inst["uid"]
    tf = eff.get("trigger_filter")
    if tf:
        if sident is None:
            return False
        if eff.get("trigger_exclude_self") and suid == inst["uid"]:
            return False
        if not ID.match_filter(sident, tf):
            return False
        return True
    return False


def collect(state, events):
    if not events:
        return []
    ev_index = {}
    for ev in events:
        ev_index.setdefault(ev.get("type"), []).append(ev)
    out = []
    seen = set()
    for z in _SRC_ZONES:
        for inst in getattr(state, z):
            if inst.get("token") or inst.get("cid", 0) <= 0:
                continue
            try:
                cs = EP.card_semantics(inst["cid"])
            except Exception:
                continue
            for eff in cs["effects"]:
                if not eff.get("trigger_like"):
                    continue
                if any(u.get("kind") in ("event_reason",)
                       for u in eff.get("unmodeled") or ()):
                    continue
                if eff.get("zones") and z not in eff["zones"]:
                    continue
                hk = eff.get("hopt_key")
                if hk and hk in state.hopt:
                    continue
                types = _event_types(eff)
                for t in types:
                    for ev in ev_index.get(t, ()):
                        if not match_subject(inst, eff, ev):
                            continue
                        key = (inst["uid"], eff.get("eid"), t,
                               ev.get("subject_uid"))
                        if key in seen:
                            continue
                        seen.add(key)
                        out.append({
                            "inst_uid": inst["uid"], "cid": inst["cid"],
                            "eid": eff.get("eid"), "event_type": t,
                            "event": {k: v for k, v in ev.items()
                                      if k != "subject_ident"},
                        })
    return out


def trigger_action(state, pending):
    uid = pending.get("inst_uid")
    z, inst = find_inst(state, uid)
    if inst is None:
        return None
    cs = EP.card_semantics(inst["cid"])
    eff = next((e for e in cs["effects"]
                if e.get("eid") == pending.get("eid")), None)
    if eff is None:
        return None
    return {"type": "trigger", "inst_uid": uid, "uid": uid,
            "cid": inst["cid"], "eid": eff.get("eid"), "eff": eff,
            "zone": z, "pending": pending}
