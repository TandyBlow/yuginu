"""Selection, copies and step helpers for plan_moves."""
from . import plan_state as PS, semantics as SM, support_index as SI

ZKEY = {"HAND": "hand", "GRAVE": "grave", "MZONE": "field", "ONFIELD": "field",
        "DECK": "deck", "SZONE": "szone", "EXTRA": "extra", "REMOVED": "removed"}
PAYOFF = {"search": "search", "send_to_grave": "grave_setup",
          "summon_self": "special_summon", "summon_deck": "deck_summon",
          "summon_from_hand": "special_summon", "revive": "revive",
          "destroy": "removal", "draw": "draw", "set_szone": "set_quick",
          "to_deck": "recycle", "to_hand": "recycle"}



def _move(st, cid, src_key, dest_upper):
    dk = ZKEY.get(dest_upper)
    if dk is None or st.get(src_key, {}).get(cid, 0) <= 0:
        return False
    st[src_key][cid] -= 1
    if st[src_key][cid] <= 0:
        del st[src_key][cid]
    if dk not in st:
        st[dk] = Counter()
    st[dk][cid] += 1
    return True


def _sel(st, zones, flt, act_cid, opts, open_hand=False):
    """List of (cid, from_zone, need_open, need_support) selections."""
    zones = [str(z).upper() for z in zones or ()]
    out, seen = [], set()
    for z in zones:
        k = ZKEY.get(z)
        if not k:
            continue
        for c, n in st.get(k, {}).items():
            if n > 0 and c != act_cid and c not in seen and SM.matches(c, flt):
                seen.add(c)
                out.append((c, z, False, False))
    if "HAND" in zones and open_hand and opts.get("allow_hand_open", True):
        for c in PS.candidates(st, ["DECK"], flt, exclude=(act_cid,),
                               cap=8, prefer=st["prefer"], allow_support=False):
            if c not in seen and st["deck"].get(c, 0) > 0:
                seen.add(c)
                out.append((c, "HAND", True, False))
    if "DECK" in zones and opts.get("allow_support", True):
        for c in SI.first_support(flt, exclude=(act_cid,) + tuple(seen),
                                  limit=2, zone="DECK"):
            if c not in seen:
                seen.add(c)
                out.append((c, "DECK", False, True))
    pref = [int(x) for x in (st.get("prefer") or ())]
    def key(x):
        c = x[0]
        pi = pref.index(c) if c in pref else len(pref) + int(c)
        return (pi, 0 if x[2] else 1)
    out.sort(key=key)
    return out[:int(opts.get("target_cap", 4))]



def _cs(step):
    out = dict(step)
    for k in ("targets", "search", "discard", "choices"):
        if k in step:
            out[k] = list(step[k])
    if "costs" in step:
        out["costs"] = [dict(x) for x in step["costs"]]
    return out


def _co(outcome):
    out = dict(outcome)
    for k in ("moves", "payoffs", "external"):
        out[k] = list(outcome.get(k) or ())
    return out



def _apply_select(s, cand, fz, need_open, sup, cid, opts):
    if need_open:
        if s["hand_used"] >= 5 or s["deck"].get(cand, 0) <= 0:
            return False
        if cand not in s["hand_opened"]:
            s["hand_init"].append(cand)
            s["hand_opened"].add(cand)
        s["hand_used"] += 1
        s["deck"][cand] -= 1
        if s["deck"][cand] <= 0:
            del s["deck"][cand]
        s["hand"][cand] += 1
    if sup and s["deck"].get(cand, 0) <= 0:
        PS.add_support(s, cand, {"auto": True})
    return True


def _finish_step(s, step, outcome, mv_out, tag, evs, prev_events, cid, cand,
                 extra_ext=None):
    for p in sorted(s["prov"].get(cand, ())) if cand is not None else ():
        if p != cid:
            s["deps"].append({"from": p, "to": cid, "via": mv_out["op"]})
    if cand is not None and cand != cid and mv_out["op"] in (
            "search", "send_to_grave", "summon_deck", "revive",
            "summon_from_hand", "set_szone"):
        s["prov"].setdefault(cand, set()).add(cid)
    outcome["moves"].append(mv_out)
    if tag and tag not in outcome["payoffs"]:
        outcome["payoffs"].append(tag)
    for ext in extra_ext or ():
        if not any(e.get("kind") == ext.get("kind") and
                   e.get("cid") == ext.get("cid")
                   for e in outcome.get("external") or ()):
            outcome["external"].append(ext)
    if evs:
        s["window"] = list(prev_events) + list(evs)
