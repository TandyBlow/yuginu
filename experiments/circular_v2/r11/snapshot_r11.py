"""Full endboard-state extraction and diffing from extended snap2."""


def _cards(entries):
    out = []
    for c in entries or ():
        rec = {"code": int(c["code"]),
               "sequence": int(c.get("sequence", -1)),
               "position": int(c.get("position", 0)),
               "disabled": bool(c.get("disabled", False))}
        if c.get("overlays"):
            rec["overlays"] = [int(x["code"]) if isinstance(x, dict)
                               else int(x) for x in c["overlays"]]
        out.append(rec)
    return out


def _zone(zones, p):
    z = (zones or {}).get(str(p)) or {}
    return {name: _cards(z.get(name)) for name in
            ("hand", "mzone", "szone", "grave", "removed", "extra",
             "fzone")}


def full_state(snap):
    if snap is None:
        return None
    zones = snap.get("zones") or {}
    out = {
        "turn_player": snap.get("turn_player"),
        "turn_count": snap.get("turn_count"),
        "phase": snap.get("phase"),
        "lp": list(snap.get("lp") or []),
        "deck_counts": list(snap.get("deck_counts") or []),
        "deck_order": snap.get("deck_order") or [],
        "zones": {str(p): _zone(zones, p) for p in (0, 1)},
        "normal_summon_activity": list(snap.get("normal_summon_activity") or []),
        "activity": snap.get("activity") or [],
        "chain": snap.get("chain") or [],
        "restrictions": snap.get("restrictions") or {},
        "blocked_effects": snap.get("blocked_effects") or [],
        "dyn_effects": snap.get("dyn_effects") or {},
        "player_effects": snap.get("player_effects") or {},
        "flags": snap.get("flags") or {},
        "unsupported": ["counters", "continuous_effect_targets"],
    }
    return out


def card_counts(state):
    out = {}
    for p in ("0", "1"):
        z = (state.get("zones") or {}).get(p) or {}
        for name in ("hand", "mzone", "szone", "grave", "removed", "extra",
                     "fzone"):
            out[(p, name)] = sorted(int(c["code"]) for c in z.get(name, ()))
    return out


def faceup_extra(state, p="0"):
    z = ((state.get("zones") or {}).get(p) or {}).get("extra") or []
    return sorted(int(c["code"]) for c in z if int(c.get("position", 0)) & 8 == 0)


def diff_state(before, after):
    if before is None or after is None:
        return {"available": False}
    cb = card_counts(before)
    ca = card_counts(after)
    moved = []
    for key in sorted(set(cb) | set(ca)):
        bl, al = list(cb.get(key, [])), list(ca.get(key, []))
        removed = list(bl)
        added = []
        for code in al:
            if code in removed:
                removed.remove(code)
            else:
                added.append(code)
        if removed or added:
            moved.append({"player": key[0], "zone": key[1],
                          "removed": sorted(removed), "added": sorted(added)})
    return {
        "available": True,
        "moved": moved,
        "lp_before": before.get("lp"), "lp_after": after.get("lp"),
        "deck_counts_before": before.get("deck_counts"),
        "deck_counts_after": after.get("deck_counts"),
        "activity_before": before.get("activity"),
        "activity_after": after.get("activity"),
        "restrictions_before": before.get("restrictions"),
        "restrictions_after": after.get("restrictions"),
        "chain_before": before.get("chain"),
        "chain_after": after.get("chain"),
        "phase_before": before.get("phase"),
        "phase_after": after.get("phase"),
        "turn_before": before.get("turn_count"),
        "turn_after": after.get("turn_count"),
    }


def impact_signature(diff):
    """Compact deterministic signature for functional-equivalence checks."""
    if not diff or not diff.get("available"):
        return None
    moved = tuple(sorted(
        (m["player"], m["zone"], tuple(m["removed"]), tuple(m["added"]))
        for m in diff.get("moved", ())))
    lp = tuple(diff.get("lp_after") or ())
    return {"moved": moved, "lp": lp,
            "restrictions": diff.get("restrictions_after")}
