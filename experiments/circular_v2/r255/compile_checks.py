"""Role map and expected outcome checks for compiled plans."""
OP_CHECK = {"search": "in_hand", "send_to_grave": "in_grave",
            "summon_self": "in_field", "summon_deck": "in_field",
            "summon_from_hand": "in_field", "revive": "in_field",
            "set_szone": "in_szone", "normal_summon": "in_field"}


def role_map(plan):
    roles = {}
    def add(cid, role):
        if cid is None:
            return
        cid = int(cid)
        roles.setdefault(cid, [])
        if role not in roles[cid]:
            roles[cid].append(role)
    for c in plan.get("start") or ():
        add(c, "start")
    for c in plan.get("hand_init") or ():
        add(c, "opening_hand")
    for s in plan.get("steps") or ():
        op = s.get("op")
        c = s.get("card")
        add(c, "normal_summon" if op == "normal_summon" else
            ("trigger_effect" if op == "trigger" else "activate_effect"))
        for x in s.get("targets") or ():
            add(x, "target")
        for x in s.get("search") or ():
            add(x, "deck_selected")
        for x in s.get("discard") or ():
            add(x, "discarded")
        for x in s.get("costs") or ():
            add(x.get("cid"), "cost")
    for o in plan.get("outcomes") or ():
        for mv in o.get("moves") or ():
            t = mv.get("target")
            if t is not None:
                add(t, "move_" + str(mv.get("op")))
    for sup in plan.get("support") or ():
        add(sup.get("cid"), "auto_completed_support")
    return {str(k): v for k, v in roles.items()}


def _checks(plan):
    checks, n = [], 0
    zf = plan.get("zones") or {}
    def has(t, z):
        return str(int(t)) in (zf.get(z) or {})
    def zone_check(t, op):
        if op == "search":
            for z, k in (("hand", "in_hand"), ("field", "in_field"),
                         ("grave", "in_grave")):
                if has(t, z):
                    return k
        elif op in ("normal_summon", "summon_self", "summon_deck",
                    "summon_from_hand", "revive"):
            for z, k in (("field", "in_field"), ("grave", "in_grave"),
                         ("hand", "in_hand")):
                if has(t, z):
                    return k
        elif op == "send_to_grave":
            for z, k in (("grave", "in_grave"), ("hand", "in_hand"),
                         ("field", "in_field")):
                if has(t, z):
                    return k
        elif op == "set_szone" and has(t, "szone"):
            return "in_szone"
        for z, k in (("hand", "in_hand"), ("field", "in_field"),
                     ("grave", "in_grave"), ("szone", "in_szone"),
                     ("removed", "in_removed")):
            if has(t, z):
                return k
        return OP_CHECK.get(op)
    def add(kind, cid=None, **kw):
        nonlocal n
        n += 1
        rec = {"id": "c%d" % n, "kind": kind}
        if cid is not None:
            rec["cid"] = int(cid)
        rec.update(kw)
        checks.append(rec)
    for s in plan.get("steps") or ():
        if s.get("op") in ("activate", "trigger"):
            add("chain_activated", s.get("card"))
    seen = set()
    for o in plan.get("outcomes") or ():
        for mv in o.get("moves") or ():
            op, t = mv.get("op"), mv.get("target")
            if t is None:
                continue
            if op in OP_CHECK:
                key = (t, op)
                if key in seen:
                    continue
                seen.add(key)
                kind = zone_check(t, op)
                if kind:
                    add(kind, t)
                if op in ("search", "summon_deck", "send_to_grave",
                          "set_szone") and \
                        t not in set(plan.get("hand_init") or ()):
                    add("not_in_initial_hand", t)
            elif op == "destroy" and mv.get("controller") == "opp":
                add("opp_removed", t)
            elif op == "draw":
                add("draw_at_least", n=1)
    return checks


