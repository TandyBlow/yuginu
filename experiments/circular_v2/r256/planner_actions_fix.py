"""Corrected next-action enumeration for R25.6 (field triggers exclude self)."""
from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r255 import plan_state as PS, plan_apply as PA
from experiments.circular_v2.r255 import semantics as SM


def _event_matches(act, ev):
    if act.get("tkind") != "summon":
        return PS._event_matches(act, ev)
    if ev.get("kind") not in ("SUMMON_SUCCESS", "SPSUMMON_SUCCESS"):
        return False
    if act.get("self_trigger"):
        return int(ev.get("cid")) == act["card"]
    if int(ev.get("cid")) == act["card"]:
        return False
    sc = act.get("send_cond") or {}
    if sc.get("other_same_setcode"):
        ec = int(ev.get("cid"))
        return bool(set(C.setcodes(ec)) & set(C.setcodes(act["card"])))
    return True


def trigger_ready(st, cid, act):
    tkind = act["tkind"]
    if tkind == "unsupported_trigger":
        return None
    if act.get("external"):
        if act["external"] == "opponent_turn":
            return None
        return {"external": act["external"]}
    if tkind is None:
        return {}
    for ev in st["window"]:
        if _event_matches(act, ev):
            return {"event": ev}
    return None


def _sig(st):
    return (tuple((s.get("op"), s.get("card"), s.get("effect"),
                   tuple(s.get("targets") or ()), tuple(s.get("search") or ()),
                   tuple(s.get("discard") or ()),
                   tuple((c["cid"], c["zone"]) for c in s.get("costs") or ()))
                  for s in st["steps"]),
            tuple(sorted(st["hand_init"])),
            tuple(sorted((c, n) for c, n in st["support"].items())),
            tuple(sorted(st["used"].items())),
            st["normal_used"])


def _next_actions(st, opts, allow_normal=True):
    out = []
    zone_cards = set()
    for k in ("hand", "field", "grave", "szone", "extra"):
        zone_cards.update(c for c, n in st[k].items() if n > 0)
    for cid in sorted(zone_cards):
        if st["used"].get(("act", cid), 0) > 40:
            continue
        for act in SM.card_actions(cid):
            src = PS.source_zone(st, cid, act)
            if src is None:
                continue
            if act["tkind"] in ("grave", "summon", "event"):
                if act.get("external") == "opponent_turn":
                    continue
                trig = trigger_ready(st, cid, act)
                if trig is None:
                    continue
                out.append((cid, act, src, trig))
            elif act["tkind"] is None:
                if act.get("external"):
                    if act["external"] == "opponent_turn":
                        continue
                    out.append((cid, act, src,
                                {"external": act["external"]}))
                else:
                    out.append((cid, act, src, {}))
    if allow_normal and not st["normal_used"]:
        for cid in sorted(st["hand"]):
            if st["hand"][cid] <= 0 or not C.is_monster(cid) \
                    or C.is_extra(cid):
                continue
            if not any(a["tkind"] != "unsupported_trigger"
                       for a in SM.card_actions(cid)):
                continue
            out.append((cid, None, "hand", {"normal_summon": True}))
    if st["hand_used"] < 5:
        for cid in st.get("prefer") or ():
            cid = int(cid)
            if cid in zone_cards or st["deck"].get(cid, 0) <= 0:
                continue
            for act in SM.card_actions(cid):
                if act["tkind"] not in ("grave", "summon", "event"):
                    continue
                if act.get("external") == "opponent_turn":
                    continue
                if not any(str(z).upper() == "HAND" for z in act["zones"]):
                    continue
                trig = trigger_ready(st, cid, act)
                if trig is not None:
                    out.append((cid, act, "hand",
                                dict(trig, need_open_hand=True)))
    return out


def _normal_summon(st, cid):
    s = PS.clone(st)
    if s["hand"].get(cid, 0) <= 0:
        return None
    s["hand"][cid] -= 1
    if s["hand"][cid] <= 0:
        del s["hand"][cid]
    s["field"][cid] += 1
    s["normal_used"] = True
    ev = {"kind": "SUMMON_SUCCESS", "cid": cid, "from_zone": "HAND",
          "by_effect": False, "source_cid": None, "controller": "self"}
    s["window"] = [ev]
    s["steps"].append({"op": "normal_summon", "card": cid})
    s["outcomes"].append({"card": cid, "eid": "summon", "moves": [
        {"op": "normal_summon", "target": cid, "from": "HAND"}],
        "payoffs": [], "external": list(s.get("external") or [])})
    s["depth"] += 1
    return s
