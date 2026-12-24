"""Named local contexts S0..S6 used by the role analyzer."""
from . import identity as ID
from . import state as ST
from .state import State

FILLER_CID = -1
VIRTUAL_BODY_CID = -2


def filler_ident():
    return {
        "code": 0, "name": "虚拟填充卡", "desc": "", "name_key": "__filler__",
        "flags": {k: False for k in ("monster", "spell", "trap", "normal",
                                     "effect", "fusion", "synchro",
                                     "tuner", "xyz", "link", "pendulum",
                                     "extra_deck", "vanilla")},
        "type": 0, "race": 0, "attr": 0, "race_id": 0, "attr_id": 0,
        "level": 0, "rank": 0, "link": 0, "atk": 0, "def": 0,
        "atk_raw": 0, "def_raw": 0, "setcode": 0, "archetypes": [],
        "archetype_ids": [], "scales": (0, 0), "arrows": [],
    }


def virtual_body_ident():
    return {
        "code": 0, "name": "虚拟通常怪兽", "desc": "",
        "name_key": "__neutral_body__",
        "flags": {"monster": True, "spell": False, "trap": False,
                  "normal": True, "effect": False, "fusion": False,
                  "synchro": False, "tuner": False, "xyz": False,
                  "link": False, "pendulum": False, "extra_deck": False,
                  "vanilla": True},
        "type": ID.TYPE_MONSTER | ID.TYPE_NORMAL, "race": "WARRIOR",
        "attr": "EARTH",
        "race_id": {v: k for k, v in ID.RACES.items()}.get("WARRIOR", 0),
        "attr_id": {v: k for k, v in ID.ATTRS.items()}.get("EARTH", 0),
        "level": 4, "rank": 0,
        "link": 0, "atk": 1800, "def": 1200, "atk_raw": 1800,
        "def_raw": 1200, "setcode": 0, "archetypes": [],
        "archetype_ids": [], "scales": (0, 0), "arrows": [],
    }


def _add_filler(state):
    inst = state.new_inst(FILLER_CID, ident=filler_ident(), prov="filler",
                          faceup=True)
    state.hand.append(inst)
    return inst


def neutral_body_card(deck):
    """Pick a low-complexity normal-summonable deck monster as stand-in."""
    from . import effect_parse as EP
    best, best_score = None, None
    for cid in sorted(set(deck.get("main") or [])):
        ident = ID.identity(cid)
        f = ident["flags"]
        if not f.get("monster") or f.get("extra_deck"):
            continue
        if not (1 <= (ident.get("level") or 0) <= 4):
            continue
        cs = EP.card_semantics(cid)
        neff = len(cs.get("effects") or [])
        # prefer a non-tuner effect monster so material costs work
        if f.get("effect") and not f.get("tuner"):
            kind_rank = 0
        elif f.get("effect"):
            kind_rank = 1
        else:
            kind_rank = 2
        score = (kind_rank, neff, cid)
        if best_score is None or score < best_score:
            best, best_score = cid, score
    return best


def _add_body(state, deck, prov="setup"):
    cid = neutral_body_card(deck)
    if cid is None:
        inst = state.new_inst(VIRTUAL_BODY_CID, ident=virtual_body_ident(),
                              prov=prov, faceup=True)
        state.mzone.append(inst)
        return None, inst
    inst = state.new_inst(cid, prov=prov, faceup=True)
    state.mzone.append(inst)
    return cid, inst


def make_context(name, cid, deck, partner=None):
    main = list(deck.get("main") or [])
    extra = list(deck.get("extra") or [])
    ident = ID.identity(cid)
    flags = ident["flags"]
    if name == "S0_lone":
        return ST.make_initial(main, [cid], extra_cids=extra)
    if name == "S1_filler":
        st = ST.make_initial(main, [cid], extra_cids=extra)
        _add_filler(st)
        return st
    if name == "S2_field_body":
        st = ST.make_initial(main, [cid], extra_cids=extra)
        _add_body(st, deck, prov="setup")
        return st
    if name == "S3_grave_body":
        st = ST.make_initial(main, [cid], extra_cids=extra)
        body = neutral_body_card(deck)
        if body is not None:
            inst = st.new_inst(body, prov="setup_grave", faceup=True)
            st.grave.append(inst)
        return st
    if name == "S4_grave_self":
        st = ST.make_initial(main, [], extra_cids=extra)
        if 1 <= (ident.get("level") or 0) <= 4 and flags.get("monster") and \
                not flags.get("extra_deck"):
            pass
        inst = st.new_inst(cid, prov="setup_grave", faceup=True)
        st.grave.append(inst)
        return st
    if name == "S5_trap_set":
        st = ST.make_initial(main, [], extra_cids=extra)
        if flags.get("trap"):
            inst = st.new_inst(cid, prov="setup_set", faceup=False)
            inst["set_turn"] = 0
            st.szone.append(inst)
        elif flags.get("spell"):
            inst = st.new_inst(cid, prov="setup_spell", faceup=True)
            (st.fzone if flags.get("field_spell") else st.szone).append(inst)
        else:
            inst = st.new_inst(cid, prov="setup_field", faceup=True)
            st.mzone.append(inst)
            _add_body(st, deck, prov="setup")
        return st
    if name == "S6_five_hand":
        partners = []
        if partner is not None:
            partners.append(partner)
        for c in sorted(set(main)):
            if c == cid or c in partners:
                continue
            partners.append(c)
            if len(partners) >= 4:
                break
        return ST.make_initial(main, [cid] + partners[:4], extra_cids=extra)
    if name == "S_extra_field":
        st = ST.make_initial(main, [cid], extra_cids=extra)
        ex_cid = next((c for c in sorted(set(extra))
                       if ID.identity(c)["flags"].get("extra_deck")), None)
        if ex_cid is None:
            ex_cid = next((c for c in sorted(extra)), None)
        if ex_cid is not None:
            inst = st.new_inst(ex_cid, prov="setup_extra", faceup=True)
            inst["origin_extra"] = True
            if ID.identity(ex_cid)["flags"].get("link") and len(st.emz) < 1:
                st.emz.append(inst)
            else:
                st.mzone.append(inst)
        return st
    if name == "S1_partner":
        hand = [cid] + ([partner] if partner is not None else [])
        return ST.make_initial(main, hand, extra_cids=extra)
    if name == "S_extra_removed":
        return ST.make_initial(main, [cid], extra_cids=[])
    raise KeyError(name)


CONTEXTS = ("S0_lone", "S1_filler", "S2_field_body", "S3_grave_body",
            "S4_grave_self", "S5_trap_set", "S6_five_hand",
            "S_extra_removed")
