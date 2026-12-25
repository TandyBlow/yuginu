"""Prompt choices and pending-step matching for engine replay."""
from experiments.circular_v2.r252 import prompt_match as PM

ZONE = {"DECK": 1, "HAND": 2, "MZONE": 4, "SZONE": 8, "GRAVE": 16,
        "REMOVED": 32, "EXTRA": 64}
PASS_PREF = ("no_chain", "no:", "cancel", "finish", "no", "to_ep", "to_bp")


def _pass(raw):
    ch = PM.choose_pass(raw)
    if ch is not None:
        return ch
    for pref in PASS_PREF:
        for c in raw:
            if c["label"].startswith(pref):
                return c
    return None


def _pending(step):
    out = []
    for cost in step.get("costs") or ():
        if cost.get("cid") is not None:
            out.append({"kind": "cost", "cid": int(cost["cid"]),
                        "zone": ZONE.get(str(cost.get("zone") or "").upper())})
    for t in step.get("targets") or ():
        out.append({"kind": "target", "cid": int(t), "zone": None})
    for s in step.get("search") or ():
        out.append({"kind": "search", "cid": int(s), "zone": 1})
    for d in step.get("discard") or ():
        if d is None or int(d) == 0:
            out.append({"kind": "discard", "cid": None, "zone": None})
        else:
            out.append({"kind": "discard", "cid": int(d), "zone": None})
    for d in step.get("choices") or ():
        if isinstance(d, dict):
            out.append({"kind": "choice", "cid": int(d["cid"]),
                        "zone": ZONE.get(str(d.get("zone") or "").upper())})
        else:
            out.append({"kind": "choice", "cid": int(d), "zone": None})
    return out


def _consume(pending, raw):
    for i, req in enumerate(pending):
        if req.get("cid") is None:
            ch = PM.choose_first(raw, ("select",)) or raw[0]
            pending.pop(i)
            return ch
        ch = PM.find_card(raw, req["cid"], zone=req.get("zone"))
        if ch is not None:
            pending.pop(i)
            return ch
    return None


def _step_done(st):
    return st["idx"] >= len(st["steps"]) if not st["started"] else \
        not st["pending"]


def _advance(st):
    if st["started"] and not st["pending"]:
        st["idx"] += 1
        st["started"] = False


def _start(st, step):
    st["started"] = True
    st["pending"] = _pending(step)
    _advance(st)


def _auto_idle(raw, prefer_action=None):
    if prefer_action is not None:
        pref = prefer_action
        idx = 0
        cands = [c for c in raw if str(c["label"]).startswith(pref)]
        if cands:
            return cands[idx]
    return _pass(raw) or (raw[0] if raw else None)


def _choose(name, raw, st, is_self, self_st, opp_st):
    """Return (choice, note) for the active prompt and step queue."""
    def next_step():
        return st["steps"][st["idx"]] if st["idx"] < len(st["steps"]) else None
    step = next_step()
    if name == "SELECT_IDLECMD":
        if step is not None and not st["started"] and \
                step.get("op") == "trigger" and \
                opp_st["idx"] >= len(opp_st["steps"]) and \
                not opp_st["started"] and not opp_st["pending"]:
            while st["idx"] < len(st["steps"]) and \
                    st["steps"][st["idx"]].get("op") == "trigger" and \
                    not st["started"]:
                st["idx"] += 1
            step = next_step()
        if step is not None and st["started"]:
            return _pass(raw) or raw[0], "idle_pass"
        if step is not None and step.get("op") in ("normal_summon", "activate",
                                                   "trigger", "xyz_summon"):
            cid = step.get("card") if step.get("op") != "xyz_summon" \
                else step.get("target")
            if step.get("op") in ("normal_summon",):
                pref = ("summon",)
            elif step.get("op") == "xyz_summon":
                pref = ("spsummon",)
            else:
                pref = ("activate", "spsummon")
            c = PM.find_prefix_card(raw, pref, cid)
            if c is not None:
                _start(st, step)
                return c, "start_" + step["op"]
            if is_self and opp_st["idx"] < len(opp_st["steps"]):
                return _pass(raw) or raw[0], "idle_pass_wait_opp"
            return None, "plan_step_not_offered"
        return _pass(raw) or raw[0], "idle_pass"
    if name == "SELECT_PLACE":
        return raw[0], "place"
    if name == "SELECT_POSITION":
        ch = PM.choose_first(raw, ("position:1", "position:0x1"))
        return ch or raw[0], "position"
    if name == "ANNOUNCE_NUMBER":
        return raw[0], "number"
    if name == "SELECT_OPTION":
        return PM.choose_first(raw, ("option",)) or raw[0], "option"
    if name == "SELECT_CHAIN":
        if step is not None and not st["started"] and \
                step.get("op") in ("trigger", "activate"):
            c = PM.find_chain(raw, step["card"])
            if c is not None:
                _start(st, step)
                return c, "chain_start"
        return _pass(raw) or raw[0], "chain_pass"
    if name == "SELECT_EFFECTYN":
        target = step.get("card") if step is not None else None
        if target is not None and not st["started"]:
            c = PM.find_effectyn(raw, target, True)
            if c is not None:
                _start(st, step)
                return c, "effectyn_yes"
        if target is not None and st["started"] and not st["pending"]:
            c = PM.find_effectyn(raw, target, True)
            if c is not None:
                return c, "effectyn_yes_late"
        c = PM.find_effectyn(raw, target, False) if target is not None else None
        if c is None:
            c = next((x for x in raw if x["label"].startswith("no")), None)
        return c or raw[0], "effectyn_no"
    if name in ("SELECT_UNSELECT_CARD", "SELECT_MULTI"):
        if st["started"] and st["pending"]:
            c = _consume(st["pending"], raw)
            if c is not None:
                if not st["pending"]:
                    _advance(st)
                return c, "pending_unselect"
        ch = PM.choose_first(raw, ("finish",)) or _pass(raw) or raw[0]
        return ch, "unselect_finish"
    if name == "SELECT_CARD":
        if st["started"] and st["pending"]:
            c = _consume(st["pending"], raw)
            if c is not None:
                _advance(st)
                return c, "pending_card"
        if step is not None and not st["started"]:
            c = _consume(st["pending"], raw) if st["pending"] else None
            if c is not None:
                _advance(st)
                return c, "pending_card"
        c = _pass(raw) or PM.choose_first(raw, ("select",)) or raw[0]
        return c, "card_fallback"
    return _pass(raw) or raw[0], "auto_pass"


