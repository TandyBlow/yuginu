"""Capability extraction and structural state scoring (no card-value weights)."""
from . import semantics as SM, state as ST


def action_roles(pool, cid, act):
    if act.get("external") and act.get("tkind") is None:
        return set()
    ops = {m["op"] for m in act.get("moves") or ()}
    roles = set()
    if act.get("fusion"):
        roles.add("fusion")
    if ops & {"search", "to_hand"}:
        roles.add("search")
    if "send_to_grave" in ops:
        roles.add("dump")
    if ops & {"revive", "summon_deck", "summon_self", "special_summon_other"}:
        roles.add("summon")
    if ops & {"destroy", "banish", "to_deck", "release"}:
        roles.add("removal")
    if ops & {"discard", "discard_effect"}:
        roles.add("discard")
    if "draw" in ops:
        roles.add("draw")
    if act.get("tkind") in ("summon", "grave", "event"):
        roles.add("trigger")
    if act.get("tkind") is None:
        roles.add("active")
    return roles


def field_capabilities(pool, st):
    out = []
    for cid, n in st["field"].items():
        feats = pool.feat(cid)
        roles = set()
        for a in feats["actions"]:
            roles |= action_roles(pool, cid, a)
        if roles or feats["extra"]:
            out.append({"cid": int(cid), "name": feats["name"],
                        "count": int(n), "extra": feats["extra"],
                        "roles": sorted(roles)})
    out.sort(key=lambda x: x["cid"])
    return out


def gy_capabilities(pool, st):
    out = []
    for cid in st["grave"]:
        feats = pool.feat(cid)
        roles = set()
        for a in pool.feat(cid)["actions"]:
            if "GRAVE" in (a.get("zones") or ()) or a.get("tkind") == "grave":
                roles |= action_roles(pool, cid, a)
        if roles:
            out.append({"cid": int(cid), "name": feats["name"],
                        "roles": sorted(roles)})
    out.sort(key=lambda x: x["cid"])
    return out


def hand_capabilities(pool, st):
    out = []
    for cid in st["hand"]:
        feats = pool.feat(cid)
        roles = set()
        for a in feats["actions"]:
            if "HAND" in (a.get("zones") or ()):
                roles |= action_roles(pool, cid, a)
        if feats["normal_summonable"]:
            roles.add("normal")
        if roles:
            out.append({"cid": int(cid), "name": feats["name"],
                        "roles": sorted(roles)})
    out.sort(key=lambda x: x["cid"])
    return out


def capabilities(pool, st):
    fld = field_capabilities(pool, st)
    gyc = gy_capabilities(pool, st)
    hnd = hand_capabilities(pool, st)
    roles = set()
    for x in fld:
        roles |= set(x["roles"])
    return {
        "field": fld,
        "grave": gyc,
        "hand": hnd,
        "field_roles": sorted(roles),
        "extra_req": {str(k): int(v) for k, v in st["extra_req"].items()},
        "deck_req": {str(k): int(v) for k, v in st["deck_req"].items()},
        "hand_count": int(sum(st["hand"].values())),
        "field_count": int(sum(st["field"].values())),
        "grave_count": int(sum(st["grave"].values())),
        "normal_used": bool(st["normal_used"]),
        "has_board": bool(fld) or bool(st["field"]),
        "has_fusion_or_extra": any(x["extra"] for x in fld),
    }


def capability_signature(pool, st):
    caps = capabilities(pool, st)
    return (
        tuple((x["cid"], tuple(x["roles"])) for x in caps["field"]),
        tuple((x["cid"], tuple(x["roles"])) for x in caps["grave"]),
        tuple((x["cid"], tuple(x["roles"])) for x in caps["hand"]),
        tuple(sorted(caps["extra_req"].items())),
    )


def state_score(pool, st):
    s = 0.0
    for cid, n in st["field"].items():
        feats = pool.feat(cid)
        s += 8.0 * n
        if feats["actions"]:
            s += 6.0 * n
        if feats["extra"]:
            s += 4.0 * n
        s += 2.0 * len(actions_own(feats))
    for cid in st["grave"]:
        if pool.feat(cid)["gy_actions"]:
            s += 4.0
        if pool.feat(cid)["actions"]:
            s += 1.0
    for cid in st["hand"]:
        feats = pool.feat(cid)
        if feats["hand_actions"]:
            s += 3.0
        if feats["normal_summonable"]:
            s += 1.0
    s += 2.0 * len(st["extra_req"]) + 2.0 * len(st["deck_req"])
    if not st["normal_used"]:
        s += 1.0
    s -= 0.25 * int(st.get("depth", 0))
    return round(s, 3)


def actions_own(feats):
    return [a for a in feats["actions"]
            if not a.get("external") and a.get("tkind") is None]


def opening_requirements(st):
    out = []
    for s in st["opening"]:
        out.append({"slot": s["id"], "card": s.get("cid"),
                    "filter": s.get("filter") or {},
                    "filter_desc": SM.describe_filter(s.get("filter") or {}),
                    "role": s.get("role"), "reason": s.get("reason"),
                    "spent": bool(s.get("spent"))})
    return out


def route_class(st):
    reqs = opening_requirements(st)
    if len(reqs) <= 1:
        return "single"
    extra = [r for r in reqs[1:]]
    if all(not r["filter"] for r in extra):
        return "pseudo_1card_any"
    if len(reqs) == 2:
        return "2card_typed"
    return f"{len(reqs)}card_multi"


def route_yield(st, caps):
    """Distinguish realized board/GY capability from mere search+discard."""
    tier = 0
    reasons = []
    if caps["has_fusion_or_extra"]:
        tier += 3
        reasons.append("extra_monster_on_field")
    elif caps["field"]:
        tier += 2
        reasons.append("field_effect_monster")
    elif caps["field_count"] > 0:
        tier += 1
        reasons.append("field_monster")
    if caps["grave"]:
        tier += 1
        reasons.append("grave_effect_resource")
    if caps.get("hand"):
        tier += 1
        reasons.append("hand_resource")
    if caps["extra_req"]:
        tier += 1
        reasons.append("extra_deck_resource")
    if st.get("flags", {}).get("draws"):
        reasons.append("random_draw")
    return {"tier": tier, "reasons": reasons}
