"""Coarse generic raw-Lua fallback for cards without a V2 document."""
import re

from . import model as M
from .v2_raw_more import extract_raw_more

_PROT_CODES = {
    "EFFECT_IMMUNE_EFFECT": "immune_effect",
    "EFFECT_CANNOT_BE_EFFECT_TARGET": "target",
    "EFFECT_CANNOT_BE_BATTLE_TARGET": "battle_target",
    "EFFECT_INDESTRUCTABLE_BATTLE": "indestructible_battle",
    "EFFECT_INDESTRUCTABLE_EFFECT": "indestructible_effect",
    "EFFECT_DESTROY_REPLACE": "destroy_replacement",
    "EFFECT_LEAVE_FIELD_REDIRECT": "leave_replacement",
}
_LOCK_CODES = {
    "EFFECT_CANNOT_SPECIAL_SUMMON": "special_summon",
    "EFFECT_CANNOT_SUMMON": "normal_summon",
    "EFFECT_CANNOT_ACTIVATE": "activate",
    "EFFECT_CANNOT_TRIGGER": "trigger",
    "EFFECT_CANNOT_ATTACK": "attack",
    "EFFECT_CANNOT_ATTACK_ANNOUNCE": "attack_announce",
    "EFFECT_CANNOT_BE_FUSION_MATERIAL": "fusion_material",
    "EFFECT_CANNOT_BE_SYNCHRO_MATERIAL": "synchro_material",
    "EFFECT_CANNOT_BE_XYZ_MATERIAL": "xyz_material",
    "EFFECT_CANNOT_BE_LINK_MATERIAL": "link_material",
}


def _base(card_id, meta, kind, eid, **kw):
    d = dict(kind=kind, card_id=card_id, card_name=meta.get("name", ""),
             effect_id=eid, source="raw_lua", evidence="V0_raw_lua",
             state="needs_setup")
    d.update(kw)
    return M.Capability(**d)


def _scope_near(text):
    cs = set(re.findall(r"TYPE_(?:MONSTER|SPELL|TRAP)", text))
    if "TYPE_SPELL" in cs and "TYPE_TRAP" in cs:
        return "spell_trap"
    if "TYPE_SPELL" in cs:
        return "spell"
    if "TYPE_TRAP" in cs:
        return "trap"
    if "TYPE_MONSTER" in cs:
        return "monster"
    return "omni"


def _target_range(text):
    m = re.search(r"SetTargetRange\s*\(\s*([^)]*)\)", text)
    if not m:
        return []
    return [x.strip() for x in m.group(1).split(",")]


def extract_raw(card_id, meta, lua):
    caps = []
    text = lua or ""
    # protection codes
    prot = []
    for code, scope in _PROT_CODES.items():
        if code in text and scope not in prot:
            prot.append(scope)
    if prot:
        codes = [c for c in _PROT_CODES if c in text]
        caps.append(_base(card_id, meta, "protection", "raw_protection",
                          subtypes=tuple(prot),
                          resolution=["protect_" + x for x in prot],
                          target_zone="self", target_scope="self",
                          activation_group="%d:raw:protection" % card_id,
                          tags=["protection"], extra={"codes": codes,
                                                       "raw": True}))
    # locks
    locks = []
    for code, scope in _LOCK_CODES.items():
        if code in text and scope not in locks:
            locks.append(scope)
    if locks:
        tr = _target_range(text)
        tp = "self"
        if tr == ["0", "1"]:
            tp = "opponent"
        elif tr and tr != ["1", "0"]:
            tp = "both"
        codes = [c for c in _LOCK_CODES if c in text]
        caps.append(_base(card_id, meta, "lock", "raw_lock",
                          subtypes=tuple(locks),
                          resolution=["lock_" + x for x in locks],
                          target_zone="player", target_scope="player",
                          activation_group="%d:raw:lock" % card_id,
                          tags=["lock", tp],
                          extra={"codes": codes, "target_range": tr,
                                 "target_player": tp, "raw": True}))
    # negation calls (coarse; one per call occurrence)
    for i, m in enumerate(re.finditer(
            r"Duel\.(NegateActivation|NegateEffect|NegateSummon)\s*\(", text)):
        mode = {"NegateActivation": "activate", "NegateEffect": "effect",
                "NegateSummon": "summon"}[m.group(1)]
        win = text[max(0, m.start() - 1600):m.end() + 1000]
        scope = _scope_near(win)
        hard = "hard" if ("Destroy(" in win or "Remove(" in win) else "soft"
        attached = [x for x in ("destroy", "banish")
                    if (x == "destroy" and "Destroy(" in win) or
                    (x == "banish" and "Remove(" in win)]
        caps.append(_base(card_id, meta, "negate", "raw_negate_%d" % i,
                          subtypes=("negate_" + mode, "scope_" + scope,
                                    "hardness_" + hard),
                          resolution=["negate_" + mode] + attached,
                          negate_mode=mode, negate_scope=scope, hardness=hard,
                          attached_processing=attached, target_zone="chain",
                          activation_group="%d:raw:negate:%d" % (card_id, i),
                          branchy="if " in win, raw_handler="raw",
                          extra={"raw": True, "window": win[:400]}))
    # field-effect erase
    erase_codes = [x for x in ("EFFECT_DISABLE", "EFFECT_DISABLE_EFFECT",
                               "EFFECT_DISABLE_TRAPMONSTER") if x in text]
    if erase_codes or "NegateRelatedChain" in text:
        if "NegateAnyFilter" in text or "NegateMonsterFilter" in text \
                or "tp,0,LOCATION_ONFIELD" in text \
                or "tp,0,LOCATION_MZONE" in text:
            caps.append(_base(card_id, meta, "erase", "raw_erase",
                              subtypes=tuple(erase_codes) or
                              ("negate_related_chain",),
                              resolution=["negate_field_effect"],
                              target_zone="MZONE", target_scope="single",
                              negate_mode="effect", hardness="lingering",
                              activation_group="%d:raw:erase" % card_id,
                              tags=["erase"], branchy="if " in text,
                              raw_handler="raw", extra={"raw": True}))
    # opponent hand / grave / field removal
    opp_field = ("tp,0,LOCATION_MZONE" in text
                 or "tp,0,LOCATION_ONFIELD" in text
                 or "tp,0,LOCATION_SZONE" in text)
    opp_gy = ("tp,0,LOCATION_GRAVE" in text or "1-tp,0,LOCATION_GRAVE" in text)
    opp_hand = ("tp,0,LOCATION_HAND" in text or
                "1-tp,0,LOCATION_HAND" in text)
    remove = re.search(r"Duel\.(Destroy|Remove|SendtoGrave|SendtoHand|"
                       r"SendtoDeck)\s*\(", text)
    if remove and opp_field:
        sub = {"Destroy": "destroy", "Remove": "banish",
               "SendtoGrave": "send_grave", "SendtoHand": "to_hand",
               "SendtoDeck": "to_deck"}[remove.group(1)]
        all_flag = bool(re.search(r"GetMatchingGroup\s*\(\s*aux\.TRUE\s*,\s*"
                                  r"tp\s*,\s*0\s*,\s*LOCATION_MZONE", text)) \
            or bool(re.search(r"GetFieldGroup\s*\(\s*tp\s*,\s*0\s*,", text))
        caps.append(_base(card_id, meta, "removal", "raw_removal",
                          subtypes=(sub,), resolution=[sub],
                          removal_subtype=sub, target_zone="MZONE",
                          target_scope="all" if all_flag else "single",
                          target_count="all" if all_flag else 1,
                          multi_card=all_flag,
                          activation_group="%d:raw:removal" % card_id,
                          tags=["raw_removal"], branchy="if " in text,
                          raw_handler="raw", extra={"raw": True}))
    if remove and opp_gy and not opp_field:
        caps.append(_base(card_id, meta, "grave_banish", "raw_grave_banish",
                          subtypes=("banish",), resolution=["banish"],
                          removal_subtype="banish", target_zone="GRAVE",
                          target_scope="single", target_count=1,
                          activation_group="%d:raw:grave" % card_id,
                          tags=["grave_banish"], raw_handler="raw",
                          extra={"raw": True}))
    if remove and opp_hand:
        temp = remove.group(1) == "Remove"
        caps.append(_base(card_id, meta, "discard", "raw_discard",
                          subtypes=("random" if "RandomSelect" in text
                                    else "choice",) +
                                   (("temporary_banish",) if temp else
                                    ("send_grave",)),
                          resolution=["opponent_hand_disruption"],
                          target_zone="HAND", target_scope="choice",
                          target_count=1, tags=["discard"] +
                          (["temporary_banish"] if temp else []),
                          activation_group="%d:raw:discard" % card_id,
                          raw_handler="raw", extra={"raw": True}))
    return caps + extract_raw_more(card_id, meta, text, caps)
