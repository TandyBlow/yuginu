"""Convert R25.5 concrete plans into slot templates and required counts."""
from collections import Counter

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r255 import semantics as SM


def named_slot(slot, zone, cid, role="", source_cid=None):
    rec = {"slot": slot, "zone": zone, "k": "named", "cid": int(cid),
           "role": role}
    if source_cid is not None:
        rec["source_cid"] = int(source_cid)
    return rec


def match_slot(slot, zone, filters, role="", source_cid=None):
    rec = {"slot": slot, "zone": zone, "k": "match",
           "filters": list(filters or []), "role": role}
    if source_cid is not None:
        rec["source_cid"] = int(source_cid)
    return rec


def cost_filter(cid, eid, zone="HAND"):
    for a in SM.card_actions(int(cid)):
        if a.get("eid") != eid:
            continue
        for c in a.get("costs") or ():
            if zone in [str(z).upper() for z in c.get("zones") or ()]:
                return c.get("filter") or {}
        for m in a.get("moves") or ():
            if zone == "HAND" and m.get("op") == "discard_effect":
                return m.get("filter") or {}
    return {}


def required_from_r255(plan):
    hand, deck, extra = Counter(), Counter(), Counter()
    for c in plan.get("hand_init") or ():
        hand[int(c)] += 1
    steps = plan.get("steps") or ()
    outcomes = plan.get("outcomes") or ()
    noncost = set(int(c) for c in plan.get("start") or ())
    for s in steps:
        if s.get("card"):
            noncost.add(int(s["card"]))
        for k in ("targets", "search"):
            for x in s.get(k) or ():
                if x and int(x) != 0:
                    noncost.add(int(x))
    for o in outcomes:
        for mv in o.get("moves") or ():
            if mv.get("op") == "discard_effect":
                continue
            t = mv.get("target")
            if t:
                noncost.add(int(t))
    post_grave = set()
    for o in outcomes:
        for mv in o.get("moves") or ():
            if mv.get("op") in ("revive", "summon_self", "summon_from_hand"):
                if mv.get("target"):
                    post_grave.add(int(mv["target"]))
    cost_hand = Counter()
    for s in steps:
        for c in s.get("costs") or ():
            if str(c.get("zone")).upper() == "HAND":
                cost_hand[int(c["cid"])] += 1
    for c in hand:
        if c not in noncost:
            cost_hand[c] = max(cost_hand.get(c, 0), 1)
    generic, generic_deck = {}, {}
    for cid in cost_hand:
        if cid in post_grave or cid not in hand:
            continue
        flt = {}
        for s in steps:
            for c in s.get("costs") or ():
                if int(c.get("cid") or 0) == cid and \
                        str(c.get("zone")).upper() == "HAND":
                    flt = cost_filter(s.get("card"), s.get("effect"), "HAND")
        generic[cid] = flt
    for s in steps:
        for c in s.get("costs") or ():
            cid = int(c.get("cid") or 0)
            if not cid or str(c.get("zone")).upper() != "DECK":
                continue
            if cid in noncost:
                continue
            generic_deck[cid] = cost_filter(s.get("card"), s.get("effect"),
                                           "DECK")
    for s in steps:
        for c in s.get("costs") or ():
            z = str(c.get("zone")).upper()
            cid = c.get("cid")
            if not cid:
                continue
            if z == "DECK":
                deck[int(cid)] += 1
            elif z == "HAND" and int(cid) not in hand:
                hand[int(cid)] += 1
            elif z == "MZONE" and int(cid) not in hand and \
                    int(cid) not in deck:
                deck[int(cid)] += 1
    for o in outcomes:
        for mv in o.get("moves") or ():
            op, t = mv.get("op"), mv.get("target")
            frm = str(mv.get("from") or "").upper()
            if op == "destroy" or not t:
                continue
            t = int(t)
            if op in ("search", "send_to_grave", "summon_deck", "set_szone") \
                    and frm == "DECK":
                deck[t] += 1
            elif op == "normal_summon":
                if t not in hand:
                    hand[t] += 1
            elif op in ("summon_self", "revive", "summon_from_hand"):
                if t not in hand and t not in deck and t not in extra:
                    if C.is_extra(t):
                        extra[t] += 1
                    else:
                        deck[t] += 1
            elif op == "discard_effect" and t not in hand:
                hand[t] += 1
    for s in steps:
        cid = s.get("card")
        if not cid:
            continue
        cid = int(cid)
        if cid in hand or cid in deck or cid in extra:
            continue
        if C.is_extra(cid):
            extra[cid] += 1
        else:
            deck[cid] += 1
    return {"hand": hand, "deck": deck, "extra": extra, "generic": generic,
            "generic_deck": generic_deck}


def slots_from_r255(plan):
    req = required_from_r255(plan)
    hand, deck, extra = req["hand"], req["deck"], req["extra"]
    generic, generic_deck = req["generic"], req["generic_deck"]
    H, D, E = [], [], []
    for c in plan.get("hand_init") or ():
        c = int(c)
        sid = "h%d" % len(H)
        if c in generic:
            H.append(match_slot(sid, "HAND", [generic[c]] if generic[c]
                                else [], role="generic_cost", source_cid=c))
        else:
            H.append(named_slot(sid, "HAND", c, role="opening",
                                source_cid=c))
    for cid, n in sorted(deck.items()):
        for _ in range(int(n)):
            sid = "d%d" % len(D)
            if cid in generic_deck and int(n) == 1:
                D.append(match_slot(sid, "DECK", [generic_deck[cid]] if
                                    generic_deck[cid] else [],
                                    role="generic_deck_cost",
                                    source_cid=cid))
            else:
                D.append(named_slot(sid, "DECK", cid,
                                    role="deck_required", source_cid=cid))
    for cid, n in sorted(extra.items()):
        for _ in range(int(n)):
            sid = "e%d" % len(E)
            E.append(named_slot(sid, "EXTRA", cid, role="extra_required",
                                source_cid=cid))
    concrete = Counter(hand) + Counter(deck)
    extra_c = Counter(extra)
    return {"H": H, "D": D, "E": E, "required_main": concrete,
            "required_extra": extra_c, "generic_cost": sorted(generic),
            "generic_deck_cost": sorted(generic_deck),
            "hand_init": [int(c) for c in plan.get("hand_init") or ()],
            "deck_required": dict(deck), "extra_required": dict(extra)}
