"""Abstract forward action generation for generic terminal discovery."""
from . import discover_roles as R
from .discover_base import (back_n, cap_key, clone, field_n, has_grave_cost,
                            init_state, pay_gravecost, sig, take)
from .discover_eval import evaluate


def play_actions(s):
    acts = []
    for cid in sorted(s["hand"]):
        if s["hand"][cid] <= 0:
            continue
        m = R.card_meta(cid)
        r = R.roles(cid)
        ec = [a for a in r["access"] if a["kind"] == "hand_self_summon"]
        if m.get("monster") and 1 <= m.get("level", 0) <= 4 \
                and not m.get("fusion") and not m.get("synchro") \
                and not m.get("xyz") and not m.get("link") \
                and not s["normal_used"] and field_n(s) < 5:
            acts.append({"type": "normal_summon", "cid": cid})
        for a in ec:
            cap = a["cap"]
            costs = set(cap.costs or ())
            if "send_to_grave" in costs and not has_grave_cost(s, cid):
                continue
            if "discard" in costs and not any(
                    k != cid and v > 0 for k, v in s["hand"].items()):
                continue
            if field_n(s) < 5:
                acts.append({"type": "hand_self_summon", "cid": cid,
                             "cap": cap})
        if m.get("spell"):
            acts.append({"type": "activate_spell", "cid": cid})
        elif m.get("trap"):
            acts.append({"type": "set_trap", "cid": cid})
    return acts


def _targets(s, kind, cap, source_cid, score_fn):
    if kind == "search_deck":
        pool = list(s["deck"])
    elif kind == "summon_deck":
        pool = [c for c in s["deck"] if R.card_meta(c).get("monster")]
    elif kind == "place_from_deck":
        pool = [c for c in s["deck"] if R.card_meta(c).get("spell")
                or R.card_meta(c).get("trap")]
    elif kind == "revive_gy":
        pool = [c for c in s["grave"] if R.card_meta(c).get("monster")]
    elif kind == "send_deck_or_extra_to_grave":
        from . import layers as LY
        pool = [c for c in list(s["deck"]) + list(s["extra"])
                if LY.card_caps_grave(c)]
    elif kind.startswith("extra_"):
        t = R.EXTRA_MAP.get(kind)
        pool = [c for c in s["extra"] if R.card_meta(c).get(t)]
    else:
        pool = []
    if not pool:
        return []
    if score_fn:
        pool.sort(key=lambda c: (-score_fn(c, s), c))
    else:
        pool.sort()
    return pool[:6]


def access_actions(s, score_fn=None, limit=18):
    out = []
    zones = (("hand", s["hand"]), ("field", s["field"]),
             ("backrow", s["backrow"]), ("grave", s["grave"]))
    for zname, counter in zones:
        for cid in sorted(counter):
            if counter[cid] <= 0:
                continue
            for a in R.roles(cid)["access"]:
                kind = a["kind"]
                if kind == "hand_self_summon":
                    continue
                cap = a["cap"]
                if cap_key(cid, cap) in s["used"]:
                    continue
                if kind == "send_deck_or_extra_to_grave":
                    if zname not in ("field", "backrow", "hand"):
                        continue
                    for t in _targets(s, kind, cap, cid, score_fn):
                        c = clone(s)
                        take(c["deck"] if t in c["deck"] else c["extra"], t)
                        c["grave"][t] += 1
                        c["used"].add(cap_key(cid, cap))
                        c["steps"].append({"type": kind, "source": cid,
                                           "target": t})
                        out.append({"type": kind, "source": cid,
                                    "target": t, "cap": cap, "state": c,
                                    "assume": []})
                    continue
                if not R.zone_ok(cap, zname):
                    continue
                if kind.startswith("extra_") and field_n(s) < 1:
                    continue
                if kind in ("summon_deck", "revive_gy") and field_n(s) >= 5:
                    continue
                if kind == "place_from_deck" and back_n(s) >= 5:
                    continue
                costs = set(cap.costs or ())
                if "send_to_grave" in costs \
                        and not has_grave_cost(s, cid):
                    continue
                if "discard" in costs and not any(
                        k != cid and v > 0 for k, v in s["hand"].items()):
                    continue
                for t in _targets(s, kind, cap, cid, score_fn):
                    out.extend(_make_access(s, cid, zname, cap, kind, t))
    out.sort(key=lambda x: (-x.get("score", 0), x["source"],
                            x.get("target", 0)))
    return out[:limit]


def _make_access(s, cid, zname, cap, kind, t):
    c = clone(s)
    if kind.startswith("extra_"):
        take(c["extra"], t)
        c["field"][t] += 1
        c["assumptions"].append("extra_summon_materials_unmodeled")
    elif kind == "search_deck":
        take(c["deck"], t)
        c["hand"][t] += 1
    elif kind == "summon_deck":
        take(c["deck"], t)
        c["field"][t] += 1
    elif kind == "place_from_deck":
        take(c["deck"], t)
        c["backrow"][t] += 1
    elif kind == "revive_gy":
        take(c["grave"], t)
        c["field"][t] += 1
    else:
        return []
    costs = set(cap.costs or ())
    if "release" in costs and c[zname].get(cid, 0) > 0:
        take(c[zname], cid)
        c["grave"][cid] += 1
    elif "banish" in costs and c[zname].get(cid, 0) > 0 and cid != t:
        take(c[zname], cid)
        c["removed"][cid] += 1
    elif "send_to_grave" in costs:
        pay_gravecost(c, cid)
    elif "discard" in costs:
        for x in list(c["hand"]):
            if x != cid and c["hand"][x] > 0:
                take(c["hand"], x)
                c["grave"][x] += 1
                break
    c["used"].add(cap_key(cid, cap))
    c["steps"].append({"type": kind, "source": cid, "target": t,
                       "eid": cap.effect_id})
    return [{"type": kind, "source": cid, "target": t, "cap": cap,
             "state": c, "assume": list(c["assumptions"])}]


def apply_play(s, act):
    c = clone(s)
    cid = act["cid"]
    t = act["type"]
    if t == "normal_summon":
        take(c["hand"], cid)
        c["field"][cid] += 1
        c["normal_used"] = True
    elif t == "hand_self_summon":
        cap = act["cap"]
        costs = set(cap.costs or ())
        take(c["hand"], cid)
        c["field"][cid] += 1
        if "send_to_grave" in costs:
            pay_gravecost(c, cid)
        if "discard" in costs:
            for x in list(c["hand"]):
                if x != cid and c["hand"][x] > 0:
                    take(c["hand"], x)
                    c["grave"][x] += 1
                    break
        c["used"].add(cap_key(cid, cap))
    elif t == "activate_spell":
        take(c["hand"], cid)
        c["backrow"][cid] += 1
    elif t == "set_trap":
        take(c["hand"], cid)
        c["backrow"][cid] += 1
    c["steps"].append({"type": t, "cid": cid})
    return c
