"""Resolve normalized supply operations into state transitions."""
from . import matching as M
from . import state as ST
from .demands import summon_allowed
from .state import find_inst, free_mzone, state_sig

_DEST = {"grave": "grave", "removed": "removed", "hand": "hand",
         "deck": "deck", "to_hand": "hand", "to_deck": "deck"}


def add_locks(state, eff):
    for lk in eff.get("locks") or ():
        if not lk.get("resolved_on_action"):
            continue
        state.locks.append({k: lk.get(k) for k in
                            ("card", "effect", "kind", "code", "fn_name",
                             "fn", "turn", "serial", "span",
                             "owner_effect", "resolved_on_action")})


def _src_owner(state, uid):
    z, _ = find_inst(state, uid)
    return "opp" if z and z.startswith("opp_") else "self"


def _choose_move(state, s, cap, move_fn):
    zones = s.get("zones") or ["hand"]
    owner = s.get("owner") or "self"
    filt = s.get("filter") or {}
    cands = M.candidates(state, zones, owner, filt)
    out = []
    for desc in cands[:cap]:
        s2 = state.clone()
        if move_fn(s2, desc):
            out.append(s2)
    return out


def _cand_score(state, desc, kind):
    if desc[0] == "inst":
        return 0
    ident = M.desc_ident(desc)
    flags = ident["flags"]
    try:
        from . import effect_parse as EP
        cs = EP.card_semantics(desc[1])
    except Exception:
        cs = {"effects": []}
    effs = cs.get("effects") or []
    score = 1 if effs else 0
    if kind == "send_to_grave":
        for e in effs:
            if e.get("trigger_subject_self") and "TO_GRAVE" in (
                    e.get("trigger_events") or []):
                return 5
            if e.get("active") and "grave" in (e.get("zones") or []):
                return 4
    elif kind in ("search", "to_hand", "summon"):
        if flags.get("monster") and not flags.get("extra_deck"):
            lv = ident.get("level") or 0
            if 1 <= lv <= 4 and flags.get("normal"):
                score += 1
            for e in effs:
                if e.get("trigger_subject_self") and (
                        "SUMMON_SUCCESS" in (e.get("trigger_events") or [])
                        or "SPSUMMON_SUCCESS" in
                        (e.get("trigger_events") or [])):
                    return 5
                if e.get("active") and "hand" in (e.get("zones") or []):
                    return 4
                if e.get("active") and "mzone" in (e.get("zones") or []):
                    score = max(score, 3)
        else:
            for e in effs:
                if e.get("active") and "hand" in (e.get("zones") or []):
                    return 4
    return score


def _apply_one(st, eff, src, s, cap):
    k = s.get("kind")
    if k == "self_summon":
        if not isinstance(src, dict):
            return []
        uid = src.get("uid")
        z, inst = find_inst(st, uid)
        if inst is None:
            return []
        if not summon_allowed(st, inst["ident"], "mzone"):
            return []
        s2 = st.clone()
        _, inst2 = find_inst(s2, uid)
        if z.startswith("opp_"):
            return []
        setattr(s2, z, [x for x in getattr(s2, z) if x["uid"] != uid])
        if free_mzone(s2, include_emz=True) <= 0:
            return []
        if len(s2.mzone) < 5 and not inst2.get("origin_extra"):
            s2.mzone.append(inst2)
        elif len(s2.emz) < 1:
            s2.emz.append(inst2)
        elif len(s2.mzone) < 5:
            s2.mzone.append(inst2)
        else:
            return []
        inst2["prov"] = "self_summoned"
        inst2["faceup"] = True
        inst2["enter_turn"] = s2.turn
        s2.events.append(M.event(inst2, "SPSUMMON_SUCCESS", cause="effect"))
        return [s2]
    if k == "summon":
        zones = s.get("zones") or ["hand"]
        owner = s.get("owner") or "self"
        filt = s.get("filter") or {}
        cands = M.candidates(st, zones, owner, filt)
        cands.sort(key=lambda c: (-_cand_score(st, c, "summon"), str(c)))
        out = []
        for desc in cands[:cap]:
            ident = M.desc_ident(desc)
            zone_arg = "extra" if desc[0] == "extra" else "mzone"
            if not summon_allowed(st, ident, zone_arg):
                continue
            s2 = st.clone()
            extra_origin = desc[0] == "extra"
            if extra_origin and len(s2.emz) < 1:
                to_zone = "emz"
            elif len(s2.mzone) < 5:
                to_zone = "mzone"
            elif len(s2.emz) < 1:
                to_zone = "emz"
            else:
                continue
            inst = M.move_desc(s2, _remap_desc(s2, desc), to_zone,
                               prov="summoned", faceup=True)
            if inst is None:
                continue
            inst["origin_extra"] = extra_origin
            if desc[0] == "deck":
                s2.flags.setdefault("fetched", []).append(inst["uid"])
            if extra_origin:
                s2.flags.setdefault("extra_summoned", []).append(inst["cid"])
            s2.events.append(M.event(inst, "SPSUMMON_SUCCESS",
                                     cause="effect"))
            out.append(s2)
        return out
    if k in ("search", "to_hand"):
        zones = s.get("zones") or ["deck"]
        owner = s.get("owner") or "self"
        filt = s.get("filter") or {}
        cands = M.candidates(st, zones, owner, filt)
        cands.sort(key=lambda c: (-_cand_score(st, c, "search"), str(c)))
        out = []
        for desc in cands[:cap]:
            s2 = st.clone()
            d2 = _remap_desc(s2, desc)
            inst = M.move_desc(s2, d2, "hand", prov="fetched", faceup=True,
                               owner=_src_owner(s2, M.desc_uid(desc)))
            if inst is None:
                continue
            s2.flags.setdefault("fetched", []).append(inst["uid"])
            s2.events.append(M.event(
                inst, "SEARCH" if desc[0] == "deck" else "TO_HAND",
                cause="effect"))
            out.append(s2)
        return out
    if k == "send_to_grave":
        zones = s.get("zones") or ["deck"]
        owner = s.get("owner") or "self"
        filt = s.get("filter") or {}
        cands = M.candidates(st, zones, owner, filt)
        cands.sort(key=lambda c: (-_cand_score(st, c, "send_to_grave"),
                                  str(c)))
        out = []
        for desc in cands[:cap]:
            s2 = st.clone()
            d2 = _remap_desc(s2, desc)
            origin = desc[0]
            inst = M.move_desc(s2, d2, "grave", prov="sent", faceup=True)
            if inst is None:
                continue
            if origin == "deck":
                s2.flags.setdefault("deck_sent", []).append(inst["uid"])
            s2.events.append(M.event(inst, "TO_GRAVE", cause="effect"))
            out.append(s2)
        return out
    if k == "draw":
        s2 = st.clone()
        n = int(s.get("count") or 1)
        s2.drawn += n
        s2.events.append(M.event(None, "DRAW", count=n))
        return [s2]
    if k == "tokens":
        n = int(s.get("count") or 1)
        cs = _card_tokens(eff)
        s2 = st.clone()
        made = 0
        for _ in range(min(n, free_mzone(s2, include_emz=False))):
            tident = cs[0] if cs else _fallback_token()
            inst = s2.new_inst(0, ident=tident, token=True, prov="token")
            s2.mzone.append(inst)
            s2.events.append(M.event(inst, "SPSUMMON_SUCCESS",
                                     cause="token"))
            made += 1
        return [s2] if made > 0 else []
    if k in ("destroy", "banish", "to_deck", "release"):
        zones = s.get("zones") or ["mzone"]
        owner = s.get("owner") or "self"
        if k == "release":
            owner = "self"
        filt = s.get("filter") or {}
        cands = M.candidates(st, zones, owner, filt)
        out = []
        for desc in cands[:cap]:
            s2 = st.clone()
            d2 = _remap_desc(s2, desc)
            if k == "destroy":
                inst = M.move_desc(s2, d2, "grave", prov="destroyed")
                if inst:
                    s2.events.append(M.event(inst, "DESTROYED"))
                    s2.events.append(M.event(inst, "TO_GRAVE"))
            elif k == "banish":
                inst = M.move_desc(s2, d2, "removed", prov="banished")
                if inst:
                    s2.events.append(M.event(inst, "REMOVE"))
            elif k == "release":
                inst = M.move_desc(s2, d2, "grave", prov="released")
                if inst:
                    s2.events.append(M.event(inst, "RELEASE"))
                    s2.events.append(M.event(inst, "TO_GRAVE"))
            else:
                s2 = _to_deck(s2, d2)
            if s2 is not None:
                out.append(s2)
        return out
    if k == "set":
        zones = s.get("zones") or ["hand"]
        owner = s.get("owner") or "self"
        filt = s.get("filter") or {}
        cands = []
        for c in M.candidates(st, zones, owner, filt):
            if M.desc_ident(c)["flags"].get("trap"):
                cands.append(c)
        out = []
        for desc in cands[:cap]:
            s2 = st.clone()
            inst = M.move_desc(s2, _remap_desc(s2, desc), "szone",
                               prov="set_trap", faceup=False)
            if inst is None:
                continue
            inst["set_turn"] = s2.turn
            inst["ready_same_turn"] = bool(s.get("same_turn"))
            s2.events.append(M.event(inst, "SET"))
            out.append(s2)
        return out
    if k == "place_field":
        zones = s.get("zones") or ["hand", "deck"]
        owner = s.get("owner") or "self"
        filt = s.get("filter") or {}
        cands = M.candidates(st, zones, owner, filt)
        out = []
        for desc in cands[:cap]:
            s2 = st.clone()
            inst = M.move_desc(s2, _remap_desc(s2, desc), "fzone",
                               prov="field_spell", faceup=True)
            if inst is None:
                continue
            s2.events.append(M.event(inst, "ACTIVATE_FIELD"))
            out.append(s2)
        return out
    if k == "equip":
        s2 = st.clone()
        uid = src.get("uid") if isinstance(src, dict) else None
        if uid is not None:
            z, inst = find_inst(s2, uid)
            if inst is not None and z in ("grave", "mzone", "hand", "emz"):
                setattr(s2, z, [x for x in getattr(s2, z)
                                if x["uid"] != uid])
                inst["prov"] = "equip"; inst["faceup"] = True
                s2.szone.append(inst)
                s2.events.append(M.event(inst, "EQUIP"))
                return [s2]
        zones = s.get("zones") or ["mzone"]
        cands = M.candidates(s2, zones, s.get("owner") or "self",
                             s.get("filter") or {})
        if cands:
            s2.flags["equipped"] = s2.flags.get("equipped", 0) + 1
            s2.events.append(M.event(None, "EQUIP"))
            return [s2]
        return []
    if k == "steal":
        zones = s.get("zones") or ["mzone"]
        cands = M.candidates(st, zones, "opp", s.get("filter") or {})
        out = []
        for desc in cands[:cap]:
            if len(st.mzone) + len(st.emz) >= 6:
                break
            s2 = st.clone()
            uid = M.desc_uid(desc)
            z, inst = find_inst(s2, uid)
            if inst is None:
                continue
            s2.opp["mzone"] = [x for x in s2.opp["mzone"]
                               if x["uid"] != uid]
            (s2.emz if len(s2.mzone) >= 5 else s2.mzone).append(inst)
            s2.events.append(M.event(inst, "CONTROL_CHANGE"))
            out.append(s2)
        return out
    if k == "discard_effect":
        zones = s.get("zones") or ["hand"]
        cands = M.candidates(st, zones, "self", s.get("filter") or {})
        out = []
        for desc in cands[:cap]:
            s2 = st.clone()
            inst = M.move_desc(s2, _remap_desc(s2, desc), "grave",
                               prov="discarded")
            if inst is None:
                continue
            s2.events.append(M.event(inst, "TO_GRAVE"))
            out.append(s2)
        return out
    if k == "extra_normal_summon":
        s2 = st.clone()
        s2.flags["extra_normal_effects"] = \
            s2.flags.get("extra_normal_effects", 0) + 1
        s2.events.append(M.event(None, "UTILITY"))
        return [s2]
    if k == "trap_same_turn":
        s2 = st.clone()
        s2.flags["trap_same_turn_effects"] = \
            s2.flags.get("trap_same_turn_effects", 0) + 1
        s2.events.append(M.event(None, "UTILITY"))
        return [s2]
    if k in ("interaction", "utility"):
        s2 = st.clone()
        key = k + "_used"
        s2.flags[key] = s2.flags.get(key, 0) + 1
        if k == "utility" and s.get("type") == "level_change":
            from . import identity as ID
            desc = ID.identity(eff["card"]).get("desc") or ""
            delta = 0
            if "等级上升" in desc or "等级提高" in desc:
                m = __import__("re").search(r"等级(?:上升|提高)\s*(\d+)", desc)
                if m:
                    delta = int(m.group(1))
                elif "那个数量" in desc or "那个数" in desc:
                    delta = max([int(x.get("count") or 1)
                                 for x in eff.get("supplies") or ()
                                 if x.get("kind") == "tokens"] or [0])
            if delta and isinstance(src, dict):
                z, inst = find_inst(s2, src.get("uid"))
                if inst is not None:
                    ident2 = dict(inst["ident"])
                    ident2["level"] = (ident2.get("level") or 0) + delta
                    inst["ident"] = ident2
        s2.events.append(M.event(None, "INTERACTION" if k == "interaction"
                                 else "UTILITY"))
        return [s2]
    if k in ("recover", "position", "overlay"):
        s2 = st.clone()
        if k == "recover" and s.get("value"):
            s2.lp += int(s["value"])
        s2.events.append(M.event(None, "UTILITY"))
        return [s2]
    return [st]


def _remap_desc(s2, desc):
    if desc[0] == "inst":
        z, inst = find_inst(s2, desc[1]["uid"])
        return ("inst", inst) if inst is not None else desc
    return desc


def _to_deck(s2, desc):
    uid = M.desc_uid(desc)
    if uid is not None:
        z, inst = find_inst(s2, uid)
        if inst is None:
            return None
        s2 = _remove_uid(s2, uid)
        s2.deck[int(inst["cid"])] = s2.deck.get(int(inst["cid"]), 0) + 1
        s2.events.append(M.event(inst, "TO_DECK"))
        return s2
    return s2


def _remove_uid(s2, uid):
    for z in ("hand", "mzone", "emz", "szone", "fzone", "pzone", "grave",
              "removed"):
        setattr(s2, z, [x for x in getattr(s2, z) if x["uid"] != uid])
    return s2


def _card_tokens(eff):
    cid = eff.get("card")
    if not cid:
        return []
    try:
        from . import identity as ID
        return ST.parse_tokens(ID.identity(int(cid)).get("desc") or "")
    except Exception:
        return []


def _fallback_token():
    from . import identity as ID
    return {"code": 0, "name": "token", "desc": "", "name_key": "tok:token",
            "type": ID.TYPE_MONSTER | ID.TYPE_NORMAL, "race_id": 0,
            "attr_id": 0,
            "flags": {"monster": True, "spell": False, "trap": False,
                      "normal": True, "effect": False, "fusion": False,
                      "synchro": False, "tuner": False, "xyz": False,
                      "link": False, "pendulum": False, "extra_deck": False,
                      "vanilla": True},
            "race": "AQUA", "attr": "WATER", "level": 1, "rank": 0,
            "link": 0, "atk": 0, "def": 0, "is_token": True,
            "archetypes": [], "archetype_ids": [], "setcode": 0,
            "scales": (0, 0), "arrows": []}


def _group_supplies(supplies):
    plain, alts = [], []
    for s in supplies or ():
        if s.get("alt"):
            alts.append(s)
        else:
            plain.append(s)
    groups = [[s] for s in plain]
    if alts:
        groups.append(alts)
    return groups


def apply_supplies(state, eff, src, cap=3):
    groups = _group_supplies(eff.get("supplies") or ())
    states = [state]
    for g in groups:
        nxt, seen = [], set()
        for st in states:
            for s in g:
                for s2 in _apply_one(st, eff, src, s, cap):
                    key = state_sig(s2)
                    if key not in seen:
                        seen.add(key)
                        nxt.append(s2)
                    if len(nxt) >= cap * 3:
                        break
                if len(nxt) >= cap * 3:
                    break
        states = nxt[:cap * 3]
        if not states:
            return []
    return states
