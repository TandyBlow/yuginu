"""Outcome checks over real-engine replay results (split for module size)."""
from collections import Counter


def _move_log(raw_events):
    """Capture move/summon/negation events with source/target zones."""
    out = []
    for e in raw_events or ():
        if not isinstance(e, dict):
            continue
        k = e.get("kind")
        if k == "move":
            fr, to = e.get("from") or {}, e.get("to") or {}
            out.append({"kind": "move", "code": e.get("code"),
                        "from_player": fr.get("player") if isinstance(fr, dict) else None,
                        "from_location": fr.get("location") if isinstance(fr, dict) else None,
                        "to_player": to.get("player") if isinstance(to, dict) else None,
                        "to_location": to.get("location") if isinstance(to, dict) else None,
                        "reason": e.get("reason")})
        elif k in ("summon", "special_summon", "summoning", "spsummoning",
                   "summoned", "spsummoned", "chain_activate", "chain_negated",
                   "chain_disabled", "draw", "discard", "sset",
                   "destroy", "damage"):
            out.append({x: e.get(x) for x in
                        ("kind", "code", "player", "count", "controller",
                         "desc_code") if x in e})
    return out


def check_outcome2(res, checks):
    """Final-zone checks with event-history fallback for transient zones."""
    z = res.get("zones") or {}
    z0, z1 = z.get("0") or {}, z.get("1") or {}
    ml = res.get("move_log") or []
    evs = res.get("events") or []

    def moved(cid, loc, player=0):
        for m in ml:
            if m.get("kind") == "move" and m.get("code") == cid and \
                    m.get("to_location") == loc and \
                    (player is None or m.get("to_player") == player):
                return True
        return False

    def summoned(cid):
        return any(m.get("kind") in ("summon", "special_summon", "spsummoned")
                   and m.get("code") == cid for m in ml) or any(
            m.get("kind") == "move" and m.get("code") == cid and
            m.get("to_location") == 4 for m in ml)

    acts = {int(e.get("code")) for e in evs
            if e.get("kind") == "chain_activate" and e.get("code")}
    act_counts = Counter(int(e.get("code")) for e in evs
                         if e.get("kind") == "chain_activate" and
                         e.get("code"))
    need_chain = Counter(int(ck["cid"]) for ck in (checks or ())
                         if ck.get("kind") == "chain_activated")
    out = {}
    for ck in checks or ():
        k = ck.get("kind")
        cid = int(ck["cid"]) if ck.get("cid") is not None else None
        if k == "in_hand":
            out[ck["id"]] = cid in (z0.get("hand") or []) or \
                moved(cid, 2, 0) or moved(cid, 2, None)
        elif k == "not_in_initial_hand":
            out[ck["id"]] = cid not in (res.get("hand_sent") or [])
        elif k == "in_grave":
            out[ck["id"]] = cid in (z0.get("grave") or []) or \
                moved(cid, 16, 0)
        elif k == "in_field":
            out[ck["id"]] = cid in (z0.get("mzone") or []) or summoned(cid)
        elif k == "in_removed":
            out[ck["id"]] = cid in (z0.get("removed") or []) or \
                moved(cid, 32, 0)
        elif k == "in_szone":
            out[ck["id"]] = cid in (z0.get("szone") or []) or \
                moved(cid, 8, 0)
        elif k == "opp_removed":
            out[ck["id"]] = cid in (z1.get("grave") or []) or \
                cid in (z1.get("removed") or []) or \
                moved(cid, 16, 1) or moved(cid, 32, 1)
        elif k == "chain_activated":
            out[ck["id"]] = cid in acts and \
                act_counts.get(cid, 0) >= need_chain.get(cid, 1)
        elif k == "draw_at_least":
            out[ck["id"]] = sum(int(e.get("count") or 0) for e in evs
                                if e.get("kind") == "draw") >= int(ck.get("n", 1))
        elif k == "hand_count":
            out[ck["id"]] = len(z0.get("hand") or []) == int(ck["n"])
        elif k == "hand_size_at_least":
            out[ck["id"]] = len(z0.get("hand") or []) >= int(ck["n"])
        else:
            out[ck["id"]] = False
    return out


def executed(res):
    return bool(res and res.get("ok") and res.get("unclosed_steps", 0) == 0
                and res.get("unclosed_opp", 0) == 0 and not res.get("core_errors"))


def final_zone_set(res, player=None):
    z = res.get("zones") or {}
    keys = [str(player)] if player is not None else ["0", "1"]
    out = {}
    for k in keys:
        zz = z.get(k) or {}
        for zone in ("hand", "mzone", "szone", "grave", "extra", "removed"):
            for c in zz.get(zone) or ():
                out.setdefault(int(c), []).append("%s:%s" % (k, zone))
    return out
