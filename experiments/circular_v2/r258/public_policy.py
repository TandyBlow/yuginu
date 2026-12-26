"""P0/P1 public-info policies and P2 omniscient diagnostic controls."""
import copy

from experiments.circular_v2.r18 import info as INFO
from experiments.circular_v2.r258 import cardinfo as CI, handtrap as HT
from experiments.circular_v2.r258 import routes as RT
from experiments.circular_v2.r258.public_scores import cat_match, hash_key


def hand_codes(pub, viewer):
    z = (pub.get("zones") or {}).get(str(viewer)) or {}
    return [int(c.get("code") or 0) for c in z.get("hand") or ()
            if int(c.get("code") or 0) > 0]


def legal_hits(legal, codes):
    out = []
    for c in legal:
        lab = str(c.get("label"))
        for cid in codes:
            if f"c{int(cid)}" in lab and lab not in [x[1] for x in out]:
                out.append((int(cid), lab))
                break
    return out


def event_type(prompt, pub, context=None):
    chain = pub.get("chain") or []
    last = chain[-1] if chain else None
    ctx = context or {}
    if prompt == "SELECT_CHAIN":
        if last and last.get("controller") != pub.get("_viewer"):
            return "opponent_chain_link"
        if last and last.get("controller") == pub.get("_viewer"):
            return "own_chain_link"
        kinds = ctx.get("recent_event_kinds") or ()
        if "chain_activate" in kinds:
            return "opponent_chain_link"
        return "free_timing"
    if prompt in ("SELECT_CARD", "SELECT_TARGET", "SELECT_UNSELECT_CARD"):
        return "target_selection"
    return "other_prompt"


def p0_choose(prompt, legal, pub, viewer, context=None):
    """P0 fixed public rule: respond only on observable opponent event type."""
    pub = dict(pub)
    pub["_viewer"] = viewer
    et = event_type(prompt, pub, context)
    if et not in ("opponent_chain_link", "free_timing"):
        return None, {"event_type": et, "policy": "P0_fixed_public",
                      "reason": "prompt_not_respondable"}
    hits = legal_hits(legal, hand_codes(pub, viewer))
    if not hits:
        return None, {"event_type": et, "policy": "P0_fixed_public",
                      "reason": "no_handtrap_label"}
    hits.sort(key=lambda x: (0 if cat_match(x[0], et) > 0 else 1,
                             hash_key("P0", et, x[1])))
    cid, lab = hits[0]
    if cid and cat_match(cid, et) <= 0:
        return None, {"event_type": et, "policy": "P0_fixed_public",
                      "reason": "capability_mismatch", "hit": cid}
    return lab, {"event_type": et, "policy": "P0_fixed_public",
                 "chosen_cid": cid}


def p1_choose(prompt, legal, pub, viewer, context=None, deck_prior=None):
    """P1 public local choice using only public state and own hand."""
    pub = dict(pub)
    pub["_viewer"] = viewer
    et = event_type(prompt, pub, context)
    hits = legal_hits(legal, hand_codes(pub, viewer))
    if not hits:
        return None, {"event_type": et, "policy": "P1_public_local",
                      "reason": "no_handtrap_label"}
    if et not in ("opponent_chain_link", "free_timing"):
        return None, {"event_type": et, "policy": "P1_public_local",
                      "reason": "prompt_not_respondable"}
    scored = [(cat_match(cid, et), hash_key("P1", et, lab), cid, lab)
              for cid, lab in hits]
    scored.sort(reverse=True)
    score, _, cid, lab = scored[0]
    if score <= 0:
        return None, {"event_type": et, "policy": "P1_public_local",
                      "reason": "capability_mismatch"}
    return lab, {"event_type": et, "policy": "P1_public_local",
                 "chosen_cid": cid, "score": score,
                 "visible_opp_field": [
                     c.get("code") for c in
                     ((pub.get("zones") or {}).get(
                         str(viewer ^ 1)) or {}).get("mzone") or ()]}


def p2_choose(prompt, legal, pub, viewer, hidden_hand, context=None):
    """P2 omniscient diagnostic: may use hidden opponent hand."""
    pub2 = dict(pub)
    pub2["_viewer"] = viewer
    et = event_type(prompt, pub2, context)
    hits = legal_hits(legal, hand_codes(pub, viewer))
    if not hits or et not in ("opponent_chain_link", "free_timing"):
        return None, {"event_type": et, "policy": "P2_omniscient",
                      "reason": "no_public_option"}
    hidden_cats = set()
    hidden_types = {"monster": False, "spell": False, "trap": False}
    for cid in hidden_hand:
        cid = int(cid)
        try:
            hidden_cats |= set(HT.capability(cid).get("categories") or ())
        except Exception:
            pass
        if CI.is_trap(cid):
            hidden_types["trap"] = True
        elif CI.is_spell(cid):
            hidden_types["spell"] = True
        elif CI.is_monster(cid):
            hidden_types["monster"] = True
    def p2_score(cid):
        cats = set(HT.capability(cid).get("categories") or ())
        bonus = 0
        if hidden_cats & {"gy_disruption", "hand_activation_negate_activation"} \
                and cats & {"gy_disruption", "banish",
                            "hand_activation_negate_activation"}:
            bonus += 2
        if hidden_types["trap"] and "traps_from_hand" in cats:
            bonus += 1
        if hidden_types["spell"] and cats & {"destroy", "banish",
                                             "hand_activation_effect_negate"}:
            bonus += 1
        if hidden_types["monster"] and cats & {"destroy",
                                               "hand_activation_effect_negate"}:
            bonus += 1
        return cat_match(cid, et) + bonus
    scored = [(p2_score(cid), hash_key("P2", et, lab), cid, lab)
              for cid, lab in hits]
    scored.sort(reverse=True)
    score, _, cid, lab = scored[0]
    return lab, {"event_type": et, "policy": "P2_omniscient",
                 "chosen_cid": cid, "score": score,
                 "hidden_info_used": True,
                 "hidden_hand": list(hidden_hand),
                 "hidden_categories": sorted(hidden_cats),
                 "hidden_types": hidden_types}


def public_control(snap, viewer, prompt, legal, alt_hidden_hand,
                   context=None):
    """Same public observation, different hidden opponent hand control."""
    pub = INFO.public_observation(snap, viewer)
    snap2 = copy.deepcopy(snap)
    z = (snap2.get("zones") or {}).get(str(viewer ^ 1))
    if z is not None and "hand" in z:
        h = list(z.get("hand") or ())
        for i in range(len(h)):
            cid = (alt_hidden_hand[i] if i < len(alt_hidden_hand)
                   else h[i].get("code"))
            h[i] = dict(h[i], code=int(cid or 0))
        z["hand"] = h
    pub2 = INFO.public_observation(snap2, viewer)
    d1 = INFO.public_digest(pub)
    d2 = INFO.public_digest(pub2)
    c0a, i0a = p0_choose(prompt, legal, pub, viewer, context)
    c0b, i0b = p0_choose(prompt, legal, pub2, viewer, context)
    c1a, i1a = p1_choose(prompt, legal, pub, viewer, context)
    c1b, i1b = p1_choose(prompt, legal, pub2, viewer, context)
    hid = [int(c.get("code") or 0) for c in
           ((snap.get("zones") or {}).get(str(viewer ^ 1)) or {}).get(
               "hand") or ()]
    c2, i2 = p2_choose(prompt, legal, pub, viewer, hid, context)
    return {
        "public_digest_equal": d1 == d2, "digest_1": d1, "digest_2": d2,
        "p0_choice_1": c0a, "p0_choice_2": c0b,
        "p0_agree": c0a == c0b, "p0_info": [i0a, i0b],
        "p1_choice_1": c1a, "p1_choice_2": c1b,
        "p1_agree": c1a == c1b, "p1_info": [i1a, i1b],
        "p2_choice": c2, "p2_info": i2,
        "hidden_hand_original": hid, "hidden_hand_alternative":
        list(alt_hidden_hand),
    }
