"""Zone index and per-step state diff."""
ZONES = ("hand", "mzone", "emz", "szone", "fzone", "pzone", "grave",
         "removed")
OPP_ZONES = ("mzone", "szone", "grave", "removed", "hand")


def zone_index(state):
    out = {}
    for z in ZONES:
        for x in getattr(state, z):
            out[x["uid"]] = (z, x)
    for z in OPP_ZONES:
        for x in state.opp.get(z) or ():
            out[x["uid"]] = ("opp_" + z, x)
    return out


def _pending_sig(p):
    return (p.get("cid"), p.get("eid"), p.get("event_type"),
            p.get("inst_uid"))


def diff(before, after):
    b, a = zone_index(before), zone_index(after)
    moved, new, gone = [], [], []
    for uid, (z, x) in b.items():
        if uid not in a:
            gone.append({"uid": uid, "cid": int(x.get("cid") or 0),
                         "from": z})
            continue
        z2, x2 = a[uid]
        if z2 != z:
            moved.append({"uid": uid, "cid": int(x.get("cid") or 0),
                          "from": z, "to": z2,
                          "prov": x2.get("prov"),
                          "faceup": bool(x2.get("faceup")),
                          "token": bool(x2.get("token"))})
    for uid, (z, x) in a.items():
        if uid not in b:
            new.append({"uid": uid, "cid": int(x.get("cid") or 0),
                        "to": z, "prov": x.get("prov"),
                        "token": bool(x.get("token")),
                        "faceup": bool(x.get("faceup"))})
    deck_delta = {}
    for c in set(before.deck) | set(after.deck):
        d = int(after.deck.get(c, 0)) - int(before.deck.get(c, 0))
        if d:
            deck_delta[int(c)] = d
    extra_delta = {}
    for c in set(before.extra) | set(after.extra):
        d = int(after.extra.get(c, 0)) - int(before.extra.get(c, 0))
        if d:
            extra_delta[int(c)] = d
    opp_deck_delta = {}
    bd, ad = before.opp.get("deck") or {}, after.opp.get("deck") or {}
    for c in set(bd) | set(ad):
        d = int(ad.get(c, 0)) - int(bd.get(c, 0))
        if d:
            opp_deck_delta[int(c)] = d
    old_locks = {(lk.get("kind"), lk.get("card"), lk.get("effect"))
                 for lk in before.locks}
    locks_added = [lk.get("kind") for lk in after.locks
                   if (lk.get("kind"), lk.get("card"),
                       lk.get("effect")) not in old_locks]
    old_pend = {_pending_sig(p) for p in (before.pending or ())}
    pending_added = [_pending_sig(p) for p in (after.pending or ())
                     if _pending_sig(p) not in old_pend]
    flags = {}
    for k in ("extra_normal_effects", "trap_same_turn_effects",
              "interaction_used", "utility_used", "static_extra_normal_used",
              "tribute_summons"):
        d = int(after.flags.get(k) or 0) - int(before.flags.get(k) or 0)
        if d:
            flags[k] = d
    for k in ("fetched", "deck_sent", "extra_summoned"):
        la = len(after.flags.get(k) or ())
        lb = len(before.flags.get(k) or ())
        if la != lb:
            flags[k + "_count"] = la - lb
    return {
        "moved": moved, "new": new, "gone": gone,
        "deck_delta": deck_delta, "extra_delta": extra_delta,
        "opp_deck_delta": opp_deck_delta,
        "normal_used_delta": after.normal_used - before.normal_used,
        "extra_normal_delta": after.extra_normal - before.extra_normal,
        "hopt_added": sorted(set(after.hopt) - set(before.hopt)),
        "locks_added": locks_added, "pending_added": pending_added,
        "flags": flags, "drawn_delta": after.drawn - before.drawn,
        "lp_delta": after.lp - before.lp,
    }
