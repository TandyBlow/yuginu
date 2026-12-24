"""Compact own-information state view and signatures for R22."""
import hashlib
import json

OWN_ZONES = ("hand", "mzone", "szone", "grave", "removed", "extra", "fzone")


def _cards(lst, owner, viewer, zone):
    out = []
    for c in lst or []:
        code = c.get("code")
        if owner != viewer:
            code = None
        out.append({
            "code": code, "sequence": c.get("sequence"),
            "position": c.get("position"), "fid": c.get("fid"),
            "disabled": bool(c.get("disabled")),
            "overlay": [(o.get("code") if owner == viewer else None)
                        for o in (c.get("overlays") or [])],
        })
    return out


def compact_state(snap, viewer=1):
    """Own-information projection; opponent hidden cards are stripped."""
    opp = 0 if viewer == 1 else 1
    z = snap.get("zones") or {}
    own_z = {zone: _cards((z.get(str(viewer)) or {}).get(zone),
                          viewer, viewer, zone) for zone in OWN_ZONES}
    atkdef = snap.get("atkdef") or {}
    atk_rows = {r.get("sequence"): r for r in
                (atkdef.get(str(viewer)) or []) if isinstance(r, dict)}
    for zone in ("mzone", "szone"):
        for c in own_z[zone]:
            r = atk_rows.get(c.get("sequence"))
            if r:
                c["atk"] = r.get("atk")
                c["defense"] = r.get("defense")
                if r.get("position") is not None:
                    c["position"] = r.get("position")
    opp_z = {}
    for zone in ("hand", "mzone", "szone", "grave", "removed", "extra",
                 "fzone"):
        raw = (z.get(str(opp)) or {}).get(zone) or []
        opp_z[zone] = [{"code": None, "sequence": c.get("sequence"),
                        "position": c.get("position")} for c in raw]
    pe = (snap.get("player_effects") or {}).get(str(viewer)) or []
    dyn = snap.get("dyn_effects") or {}
    own_fids = {c.get("fid") for zone in ("mzone", "szone")
                for c in own_z[zone] if c.get("fid") is not None}
    mon_eff = {str(fid): list(dyn.get(str(fid)) or [])
               for fid in own_fids if dyn.get(str(fid))}
    atk = snap.get("atkdef") or {}
    restr = (snap.get("restrictions") or {}).get(str(viewer)) or {}
    nsa = snap.get("normal_summon_activity")
    if isinstance(nsa, list):
        nsa = nsa[viewer] if len(nsa) > viewer else nsa
    return {
        "turn": snap.get("turn_count"), "turn_player": snap.get("turn_player"),
        "phase": snap.get("phase"), "lp": snap.get("lp"),
        "deck_counts": snap.get("deck_counts"),
        "normal_summon_activity": nsa,
        "activity": snap.get("activity"),
        "chain_len": len(snap.get("chain") or []),
        "restrictions": restr,
        "own": own_z, "opp": opp_z,
        "own_zones_counts": {k: len(v) for k, v in own_z.items()},
        "opp_zones_counts": {k: len(v) for k, v in opp_z.items()},
        "player_effects": list(pe),
        "monster_effects": mon_eff,
        "atk": {str(viewer): (atk.get(str(viewer)) or []),
                "opp": (atk.get(str(opp)) or [])},
        "flags": snap.get("flags") or {},
    }


def state_sig(cs):
    """Order-insensitive public-ish signature for dedup/novelty."""
    key = {
        "lp": cs.get("lp"), "turn_player": cs.get("turn_player"),
        "phase": cs.get("phase"),
        "nsa": cs.get("normal_summon_activity"),
        "own": {z: sorted((c.get("code"), c.get("position"))
                          for c in cs["own"].get(z, []) if c.get("code"))
                for z in OWN_ZONES},
        "opp_field": [(c.get("position"),) for c in
                      cs["opp"].get("mzone", [])] +
                     [(c.get("position"),) for c in
                      cs["opp"].get("szone", [])],
        "opp_counts": {z: len(cs["opp"].get(z, []))
                       for z in ("hand", "grave", "removed", "extra")},
        "restr": cs.get("restrictions"),
        "pe": sorted((int(x[0]), int(x[1])) for x in
                     (cs.get("player_effects") or []) if len(x) >= 2),
        "chain": cs.get("chain_len"),
    }
    blob = json.dumps(key, sort_keys=True, default=str).encode()
    return hashlib.sha256(blob).hexdigest()[:20]


def hand_codes(cs):
    return [c.get("code") for c in cs["own"].get("hand", [])]


def field_codes(cs):
    return [c.get("code") for c in cs["own"].get("mzone", [])]


def zone_codes(cs, zone):
    return [c.get("code") for c in cs["own"].get(zone, []) if c.get("code")]


def code_count(cs, zone, code):
    return sum(1 for c in cs["own"].get(zone, [])
               if c.get("code") == code)


def find_card(cs, fid=None, code=None, zone=None):
    zones = [zone] if zone else OWN_ZONES
    for z in zones:
        for c in cs["own"].get(z, []):
            if fid is not None and c.get("fid") == fid:
                return z, dict(c)
            if fid is None and code is not None and c.get("code") == code:
                return z, dict(c)
    return None, None
