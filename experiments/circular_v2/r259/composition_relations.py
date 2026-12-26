"""A-L directed composition relation classifiers (split)."""
from experiments.circular_v2.r251 import cards as C

def _produced_by_zone(eff, zone):
    return {p["cid"] for p in eff["produces"] if p.get("zone") == zone
            and p.get("cid") is not None}


def _need_zones(eff):
    return {(z["cid"], z["zone"]) for z in eff["zone_need"]}


def _filter_hit(index, cid, flt):
    return index.matches(cid, flt) if (index is not None and flt) else False


def relations(a, b, index=None):
    """All A→B directed composition relations with evidence strings."""
    out = []
    b_hand = set(b["hand_need"])
    b_zone = set(_need_zones(b))
    b_all_need = b_hand | {c for c, _ in b_zone} | set(b["deck_need"])
    b_extra = set(b["extra_need"])

    # A: resource supply (A output is B's required hand/deck/zone card)
    a_prod_hand = _produced_by_zone(a, "HAND")
    a_prod_field = _produced_by_zone(a, "FIELD")
    a_prod_grave = _produced_by_zone(a, "GRAVE")
    for p in a["produces"]:
        cid = p.get("cid")
        if cid is None:
            continue
        if cid in b_hand and cid not in a["hand_need"]:
            out.append({"kind": "A_supply", "evidence":
                        "A puts %s in hand, B needs it in hand" % cid})
        if p.get("zone") == "GRAVE" and (cid, "GRAVE") in b_zone:
            out.append({"kind": "A_supply", "evidence":
                        "A puts %s in GRAVE, B requires it in GRAVE" % cid})
        if p.get("zone") == "FIELD" and (cid, "FIELD") in b_zone:
            out.append({"kind": "A_supply", "evidence":
                        "A puts %s on field, B needs it on field" % cid})
    # generic cost slots of B matched by A outputs
    for filters in b.get("generic_hand") or ():
        for p in a["produces"]:
            cid = p.get("cid")
            if cid is not None and any(_filter_hit(index, cid, f)
                                       for f in filters):
                out.append({"kind": "A_supply", "evidence":
                            "A output %s matches B generic slot" % cid})
    # B: cost exploitation (A's paid cost triggers B's listen/zone need)
    for c in a["consumes"]:
        cid = c.get("cid")
        if (cid, "GRAVE") in b_zone and c.get("zone") != "GRAVE":
            out.append({"kind": "B_cost_use", "evidence":
                        "A pays %s (%s), B needs it in GRAVE" %
                        (cid, c.get("zone"))})
    cost_events = set()
    for c in a["consumes"]:
        if c.get("zone") == "HAND":
            cost_events.update(["to_grave", "leave_field"])
        if c.get("op") in ("banish",):
            cost_events.add("banish")
    for ev in sorted(cost_events & set(b["events_listen"])):
        out.append({"kind": "B_cost_use", "evidence":
                    "A cost produces event %s listened by B" % ev})
    # C: event exploitation
    for ev in sorted(set(a["events_produce"]) & set(b["events_listen"])):
        out.append({"kind": "C_event", "evidence":
                    "A emits %s, B listens %s" % (ev, ev)})
    # D: identity reuse (same card or same attribute/race/level/setcode)
    shared = set(a["named"]) & set(b["named"])
    if shared:
        out.append({"kind": "D_identity", "evidence":
                    "shared named card %s" % sorted(shared)})
    for c1 in a["named"]:
        for c2 in b["named"]:
            if c1 == c2:
                continue
            m1, m2 = C.meta(c1), C.meta(c2)
            same = [k for k in ("attribute", "race", "level")
                    if m1.get(k) and m1.get(k) == m2.get(k)]
            sc = set(C.setcodes(c1)) & set(C.setcodes(c2))
            if sc:
                same.append("setcode:%d" % sorted(sc)[0])
            if len(same) >= 2:
                out.append({"kind": "D_identity", "evidence":
                            "%s and %s share %s" % (c1, c2, same)})
    # E: route switch (mutual supply or shared successor)
    rev = []
    for p in b["produces"]:
        cid = p.get("cid")
        if cid in set(a["hand_need"]) | set(a["deck_need"]) | \
                {c for c, _ in _need_zones(a)}:
            rev.append(cid)
    if any(r["kind"] == "A_supply" for r in out) and rev:
        out.append({"kind": "E_route_switch", "evidence":
                    "mutual supply via %s" % sorted(set(rev))})
    # F: dead card reuse (A hand card unused in its own steps used by B)
    a_used = {p.get("cid") for p in a["produces"]} | \
        set(a["named"]) | {c.get("cid") for c in a["consumes"]}
    for cid in a["hand_need"]:
        if cid in a_used:
            continue
        if cid in set(b["hand_need"]) | {c for c, _ in b_zone} or \
                any(_filter_hit(index, cid, f)
                    for grp in b.get("generic_hand") or () for f in grp):
            out.append({"kind": "F_dead_card", "evidence":
                        "A holds unused %s; B uses it" % cid})
    # G: self-lock compatibility (check lock kinds of A cards vs B needs)
    for lk in a["locks"]:
        kind = lk.get("kind") or (lk.get("lock") or {}).get("kind")
        if kind in ("cannot_special_summon", "cannot_summon"):
            for cid in b["extra_need"]:
                if C.is_extra(cid):
                    out.append({"kind": "G_lock_conflict", "evidence":
                                "A lock %s may block B extra %s" %
                                (kind, cid)})
            if a["normal"] and b["normal"]:
                out.append({"kind": "G_lock_orderable", "evidence":
                            "A lock %s; run B before A to avoid" % kind})
    if not any(r["kind"].startswith("G_lock") for r in out):
        if a["normal"] and b["normal"]:
            out.append({"kind": "G_lock_conflict", "evidence":
                        "both need normal summon"})
        else:
            out.append({"kind": "G_lock_ok", "evidence": "no blocking locks"})
    # H: negative effect exploitation (self-release/banish/GY cost feeds B)
    for c in a["consumes"]:
        if c.get("zone") == "FIELD":
            out.append({"kind": "H_negative", "evidence":
                        "A consumes own field card %s for B" % c.get("cid")})
            break
    if any(ev in set(b["events_listen"]) for ev in ("leave_field",)):
        out.append({"kind": "H_negative", "evidence":
                    "B listens leave_field produced by A's cost/move"})
    # I: shared extra deck
    for cid in sorted(set(a["extra_need"]) & b_extra):
        out.append({"kind": "I_shared_extra", "evidence":
                    "shared extra monster %s" % cid})
    # J: utility/handtrap reuse (a named card of A has quick hand action)
    if index is not None:
        for cid in a["named"]:
            f = index.feat.get(int(cid)) or {}
            acts = f.get("actions") or ()
            utility = any(
                "HAND" in [str(z).upper() for z in (x.get("zones") or ())]
                and str(x.get("kind")).startswith("quick")
                and x.get("tkind") is None and not x.get("external")
                for x in acts)
            if utility and (cid in b_all_need or cid in a["consumes"] or
                            any(_filter_hit(index, cid, fl)
                                for grp in b.get("generic_hand") or ()
                                for fl in grp)):
                out.append({"kind": "J_utility_reuse", "evidence":
                            "utility card %s reused by B" % cid})
            if cid in b["named"] and cid != a.get("starter") and utility:
                out.append({"kind": "J_utility_reuse", "evidence":
                            "utility card %s participates in both tactics" % cid})
    # K: relay after interruption (A's card lands in GY and B revives/uses it)
    for cid in a_prod_grave | {p.get("cid") for p in a["produces"]
                               if p.get("zone") == "GRAVE"}:
        if (cid, "GRAVE") in b_zone:
            out.append({"kind": "K_relay", "evidence":
                        "A leaves %s in GRAVE; B can restart from GY" % cid})
    # L: multi-tactic handled at set level by composition.py
    return out
