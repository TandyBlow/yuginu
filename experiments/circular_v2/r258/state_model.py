"""R25.8 snapshot-to-state model: zones, owners, rule flags, overlays."""
from experiments.circular_v2.r258 import cardinfo as CI

SCHEMA = "r258_state_v1"
MZONE, SZONE, EXTRA = "mzone", "szone", "extra"


def _entry(e, zone, controller, owner_map=None):
    code = int(e.get("code") or 0)
    fid = e.get("fid")
    owner = None
    if owner_map is not None and fid is not None:
        owner = owner_map.get(fid)
    item = {"code": code, "fid": fid, "sequence": e.get("sequence"),
            "position": e.get("position"), "disabled": bool(e.get("disabled")),
            "controller": int(controller), "owner": owner,
            "owner_known": owner is not None, "zone": zone,
            "token": CI.is_token(code),
            "is_extra": CI.is_extra(code),
            "pendulum": CI.is_pendulum(code),
            "trap_monster": bool((zone == MZONE and CI.is_trap(code)) or
                                 (CI.is_monster(code) and CI.is_trap(code))),
            "equip": bool((CI.type_bits(code) & CI.T_EQUIP) or
                          (zone == SZONE and CI.is_monster(code))),
            "overlays": []}
    if zone == MZONE:
        for o in e.get("overlays") or ():
            oc = int(o.get("code") or 0) if isinstance(o, dict) else int(o)
            of = o.get("fid") if isinstance(o, dict) else None
            known = owner_map is not None and of is not None and of in owner_map
            oo = owner_map[of] if known else None
            item["overlays"].append({
                "code": oc, "fid": of, "controller": int(controller),
                "owner": oo, "owner_known": known,
                "token": CI.is_token(oc)})
    return item


def record_owners(owner_map, snap):
    """Record first-seen owner (zone player) for every visible fid/overlay."""
    for ps in ("0", "1"):
        zp = (snap.get("zones") or {}).get(ps) or {}
        for src in ("hand", "mzone", "szone", "grave", "removed", "extra",
                    "fzone"):
            for e in zp.get(src) or ():
                if not isinstance(e, dict):
                    continue
                fid = e.get("fid")
                if fid is not None:
                    owner_map.setdefault(fid, int(ps))
                for o in e.get("overlays") or ():
                    if isinstance(o, dict) and o.get("fid") is not None:
                        owner_map.setdefault(o["fid"], int(ps))
    return owner_map


def _player(pl, controller, owner_map):
    out = {"hand": [], "mzone": [], "szone": [], "grave": [],
           "banished": [], "extra": [], "extra_faceup": [], "deck_count": 0}
    for z, src in (("hand", "hand"), ("mzone", "mzone"), ("szone", "szone"),
                   ("grave", "grave"), ("banished", "removed"),
                   ("extra_faceup", "fzone")):
        for e in pl.get(src) or ():
            if not isinstance(e, dict):
                e = {"code": e}
            out[z].append(_entry(e, z, controller, owner_map))
    for e in pl.get("extra") or ():
        if not isinstance(e, dict):
            e = {"code": e}
        pos = int(e.get("position") or 0)
        z = "extra_faceup" if pos & 4 else "extra"
        out[z].append(_entry(e, z, controller, owner_map))
    return out


def from_snapshot(snap, owner_map=None):
    st = {"schema": SCHEMA, "turn": snap.get("turn_count"),
          "phase": snap.get("phase"), "active": snap.get("turn_player"),
          "players": {}, "chain": [], "constraints": {}}
    lps = snap.get("lp") or (8000, 8000)
    dc = snap.get("deck_counts") or (0, 0)
    for p in (0, 1):
        zp = (snap.get("zones") or {}).get(str(p)) or {}
        pl = _player(zp, p, owner_map)
        pl["lp"] = int(lps[p])
        pl["deck_count"] = int(dc[p])
        st["players"][str(p)] = pl
    for c in snap.get("chain") or ():
        st["chain"].append({"code": int(c.get("code") or 0),
                            "controller": int(c.get("controller") or 0),
                            "location": c.get("location"),
                            "sequence": c.get("sequence"),
                            "targets": [t.get("code") for t in
                                        (c.get("targets") or ())]})
    st["constraints"] = {
        "normal_summon_activity": list(snap.get("normal_summon_activity") or
                                       [0, 0]),
        "flags": snap.get("flags") or {},
        "restrictions": snap.get("restrictions") or {},
        "blocked_effects": list(snap.get("blocked_effects") or ()),
        "player_effects": snap.get("player_effects") or {}}
    return st


def iter_cards(st):
    for ps in ("0", "1"):
        pl = st["players"][ps]
        for z in ("hand", "mzone", "szone", "grave", "banished", "extra",
                  "extra_faceup"):
            for e in pl[z]:
                yield ps, z, e
                for o in e.get("overlays") or ():
                    yield ps, "overlay", o
