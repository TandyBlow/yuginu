"""Contexts for R23.1 role analysis."""
from experiments.circular_v2.r23 import identity as ID

from .context_helpers import (FILLER_CID, VIRTUAL_BODY_CID, _add_filler,
                              _base, _put_field, _put_grave, _put_removed,
                              filler_ident, neutral_body_card,
                              virtual_body_ident)


def make_context(name, cid, deck, partner=None):
    main = list(deck.get("main") or [])
    extra = list(deck.get("extra") or [])
    ident = ID.identity(cid)
    flags = ident["flags"]
    h0 = [] if flags.get("extra_deck") else [cid]
    if name == "S0_lone":
        return _base(deck, h0)
    if name == "S1_filler":
        st = _base(deck, h0)
        _add_filler(st)
        return st
    if name == "S1_partner":
        return _base(deck, h0 + ([partner] if partner is not None else []))
    if name == "S2_field_body":
        st = _base(deck, h0)
        body = partner if partner is not None else neutral_body_card(deck,
                                                                      (cid,))
        if body is not None and body in main or (body is not None and
                                                  body == partner):
            _put_field(st, body)
        else:
            st.mzone.append(st.new_inst(VIRTUAL_BODY_CID,
                                        ident=virtual_body_ident(),
                                        prov="setup", faceup=True))
        return st
    if name == "S2_field_body_partner_dark":
        st = _base(deck, (h0 + [29280200]) if cid != 29280200 else h0)
        body = partner if partner is not None else neutral_body_card(deck,
                                                                      (cid,))
        if body is not None:
            _put_field(st, body)
        return st
    if name == "S3_grave_body":
        st = _base(deck, h0)
        body = partner if partner is not None else neutral_body_card(deck,
                                                                      (cid,))
        if body is not None:
            _put_grave(st, body)
        return st
    if name == "S4_grave_self":
        st = _base(deck, [])
        _put_grave(st, cid)
        return st
    if name == "S5_trap_set":
        st = _base(deck, [])
        if flags.get("trap"):
            inst = st.new_inst(cid, prov="setup_set", faceup=False)
            inst["set_turn"] = 0
            inst["ready_same_turn"] = True
            st.szone.append(inst)
            body = partner if partner is not None else \
                neutral_body_card(deck, (cid,))
            if body is not None and (body in main or body == partner):
                _put_field(st, body)
            else:
                st.mzone.append(st.new_inst(VIRTUAL_BODY_CID,
                                            ident=virtual_body_ident(),
                                            prov="setup", faceup=True))
        elif flags.get("spell"):
            inst = st.new_inst(cid, prov="setup_spell", faceup=True)
            (st.fzone if flags.get("field_spell") else st.szone).append(inst)
        else:
            st.mzone.append(st.new_inst(cid, prov="setup_field", faceup=True))
            body = neutral_body_card(deck, (cid,))
            if body is not None:
                _put_field(st, body)
        return st
    if name == "S6_five_hand":
        hand = list(h0)
        if partner is not None:
            hand.append(partner)
        for c in sorted(set(main)):
            if c == cid or c in hand:
                continue
            hand.append(c)
            if len(hand) >= 5:
                break
        return _base(deck, hand[:5])
    if name == "S_extra_field":
        st = _base(deck, h0)
        ex_cid = partner or next((c for c in sorted(set(extra))
                                  if c != cid and ID.identity(c)["flags"].get(
                                      "extra_deck")), None)
        if ex_cid is not None:
            inst = _put_field(st, ex_cid, prov="setup_extra")
            inst["origin_extra"] = True
        return st
    if name == "S_extra_removed":
        return _base(deck, h0, extra_override=[])
    if name == "S_grave_target":
        st = _base(deck, h0)
        target = partner or neutral_body_card(deck, (cid,))
        if target is not None:
            _put_grave(st, target)
        return st
    if name == "S_field_vs_reveal":
        st = _base(deck, h0)
        _put_field(st, partner if partner is not None else 29302858)
        return st
    if name == "S_field_hand_partner":
        st = _base(deck, h0 + ([partner] if partner is not None else []))
        st.mzone.append(st.new_inst(VIRTUAL_BODY_CID,
                                    ident=virtual_body_ident(),
                                    prov="setup", faceup=True))
        return st
    if name == "S_field_grave_partner":
        st = _base(deck, h0)
        fp = partner[0] if isinstance(partner, (tuple, list)) else partner
        gp = partner[1] if isinstance(partner, (tuple, list)) else partner
        if fp is not None:
            _put_field(st, fp)
        if gp is not None:
            _put_grave(st, gp)
        return st
    if name == "S_removed_archetype":
        st = _base(deck, h0)
        target = partner
        if target is None:
            for c in sorted(set(main)):
                if c != cid and ID.match_filter(ID.identity(c),
                                                {"setcards": [ident.get(
                                                    "archetype_ids", [0])[0]]
                                                 if ident.get("archetype_ids")
                                                 else []}):
                    target = c
                    break
        if target is not None:
            _put_removed(st, target)
        return st
    if name == "S_post_starter":
        st = _base(deck, h0)
        body = partner if partner is not None else neutral_body_card(deck,
                                                                      (cid,))
        if body is not None:
            _put_field(st, body)
        st.normal_used = 1
        st.flags["starter_used"] = True
        return st
    if name == "S_post_starter_same_archetype":
        st = _base(deck, h0)
        body = partner if partner is not None else neutral_body_card(deck,
                                                                      (cid,))
        if body is not None:
            _put_field(st, body)
        st.normal_used = 1
        st.flags["starter_used"] = True
        return st
    if name == "S_opp_only":
        st = _base(deck, h0)
        st.opp["mzone"].append(st.new_inst(partner or 69247929,
                                           prov="opp_initial", faceup=True))
        return st
    if name == "S_opp_field":
        st = _base(deck, h0)
        st.opp["mzone"].append(st.new_inst(partner or 69247929,
                                           prov="opp_initial", faceup=True))
        st.opp["szone"].append(st.new_inst(84569886, prov="opp_initial",
                                           faceup=True))
        return st
    if name == "S_gy_target_l2":
        st = _base(deck, h0)
        _put_grave(st, partner if partner is not None else 72291078)
        return st
    if name == "S_gy_target_archetype":
        st = _base(deck, h0)
        if partner is not None:
            _put_grave(st, partner)
        return st
    raise KeyError(name)


CONTEXTS = (
    "S0_lone", "S1_filler", "S1_partner", "S2_field_body", "S3_grave_body",
    "S4_grave_self", "S5_trap_set", "S6_five_hand", "S_extra_field",
    "S_extra_removed",
)
