"""Generic handtrap helpers: needs, hand-effect scope, resolution."""
from experiments.circular_v2.r258 import cardinfo as CI
from experiments.circular_v2.r254 import profile as PR
from experiments.circular_v2.r255 import semantics as SEM


def compact_filter(f):
    if not isinstance(f, dict):
        return {}
    out = {}
    for k in ("codes", "not_codes", "setcards", "abilities", "level_eq",
              "rank_eq", "link_eq", "faceup", "race_groups", "type_groups",
              "attr_groups"):
        v = f.get(k)
        if v not in (None, [], {}, False):
            out[k] = v
    return out


def needs(profile):
    out = []
    for n in profile.get("needs") or ():
        item = {"kind": n.get("kind"), "zones": list(n.get("zones") or ()),
                "self": bool(n.get("self")),
                "filter": compact_filter(n.get("filter") or {})}
        if item not in out:
            out.append(item)
    return out


def acts(cid):
    try:
        return list(SEM.card_actions(cid) or ())
    except Exception:
        return []


def prof(cid):
    try:
        return PR.profile(cid) or {}
    except Exception:
        return {}


def hand_scope(profile, actions, lua, hand_activation):
    eids = {e.get("eid") for e in profile.get("effects") or ()
            if "hand" in [str(z).lower() for z in (e.get("zones") or ())]}
    hand_acts = [a for a in actions
                 if "hand" in [str(z).lower() for z in (a.get("zones") or ())]]
    all_effects = list(profile.get("effects") or ())
    if hand_activation and not eids and not hand_acts and len(all_effects) == 1:
        eids = {e.get("eid") for e in all_effects}
    if hand_activation and not eids and len(actions) == 1:
        eids = {actions[0].get("eid")}
    if hand_activation and lua.get("activate_effect") and not eids and \
            len(actions) <= 2:
        eids = {a.get("eid") for a in actions
                if (a.get("kind") or "") in ("activate", "quick", "single")}
    if not hand_activation:
        return actions, list(profile.get("supplies") or ()), \
            list(profile.get("output_rows") or ()), eids
    sup = [s for s in profile.get("supplies") or () if s.get("eid") in eids]
    rows = [r for r in profile.get("output_rows") or () if r.get("eid") in eids]
    return hand_acts, sup, rows, eids


def resolution(lua, meta, hand_acts, sup, rows, eids, all_effects):
    moves = [m for a in hand_acts for m in a.get("moves") or ()]
    move_ops = {str(m.get("op")) for m in moves}
    tags = {r.get("tag") for r in rows if r.get("tag")}
    tags |= {s.get("kind") for s in sup if s.get("kind")}
    tags |= {str(t) for a in hand_acts for t in a.get("tags") or ()}
    single = len(all_effects) <= 1 or bool(
        meta.get("type", 0) & (CI.T_SPELL | CI.T_TRAP) and
        lua.get("activate_effect"))
    trust = single or bool(eids) and len(eids) == len(all_effects)
    lock_tokens = {str(x) for x in lua.get("lock_tokens") or ()}
    lock = bool(lock_tokens & {"EFFECT_CANNOT_TO_HAND", "EFFECT_CANNOT_DRAW",
                               "EFFECT_CANNOT_SPECIAL_SUMMON",
                               "EFFECT_CANNOT_SUMMON"}) or \
        bool(tags & {"cannot_draw", "cannot_to_hand"})
    res = {
        "negate_activation": bool(
            (lua.get("negate_activation") and trust) or
            "negate_activation" in tags),
        "negate_effect": bool(
            (lua.get("negate_effect") and trust) or
            (lua.get("negate_monster_filter") and trust) or
            "negate_effect" in tags or
            ("negate" in tags and single and lua.get("negate_effect"))),
        "negate_summon": bool(
            (lua.get("negate_summon") and trust) or
            "negate_summon" in tags),
        "destroy": bool((lua.get("destroy") and trust) or
                        "destroy" in move_ops),
        "banish": bool((lua.get("banish") and trust) or
                       "banish" in move_ops),
        "release": "release" in move_ops,
        "lock": lock,
        "draw": bool((lua.get("draw") and trust) or "draw" in tags or
                     "draw" in move_ops),
        "self_special": bool(
            any(s.get("kind") == "self_summon" for s in sup) or
            "summon_self" in move_ops or
            (lua.get("special_summon") and "summon_self" in tags)),
        "special_summon_other": bool(move_ops & {"summon_deck", "revive",
                                                 "summon"}),
        "search": bool("search" in move_ops or "search" in tags or
                       "to_hand" in move_ops),
        "protection": bool("protection" in tags),
        "bounce": bool(move_ops & {"to_deck", "to_hand"} or
                       "bounce" in tags),
        "burn": bool("burn" in tags or "damage" in tags),
    }
    return res
