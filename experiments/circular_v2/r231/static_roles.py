"""Static evidence about a card's effect/identity within a deck."""
from experiments.circular_v2.r23 import effect_parse as EP
from experiments.circular_v2.r23 import identity as ID
from experiments.circular_v2.r23 import materials as MAT

from . import patches

SEARCH_KINDS = {"search", "to_hand"}
SEND_KINDS = {"send_to_grave"}
ACCESS_KINDS = {"search", "to_hand", "send_to_grave", "summon", "revive"}
DIRECT_KINDS = {"self_summon", "tokens", "extra_normal_summon", "summon",
                "destroy", "banish", "steal", "equip"}
TERMINAL_KINDS = {"interaction", "destroy", "banish", "steal",
                  "discard_effect", "to_deck", "trap_same_turn",
                  "level_change"}
SUPPORT_KINDS = {"utility", "recover", "position", "equip",
                 "trap_same_turn", "extra_normal_summon", "level_change"}


def _sem(cid):
    patches.install()
    return patches._semantics(cid)


def _all_supplies(cs):
    for e in cs.get("effects") or ():
        for s in e.get("supplies") or ():
            yield e, s


def static_info(cid, deck=None):
    cid = int(cid)
    ident = ID.identity(cid)
    cs = _sem(cid)
    desc = ident.get("desc") or ""
    flags = ident["flags"]
    info = {
        "cid": cid, "name": ident.get("name"), "identity": ident,
        "semantic_status": cs.get("status"),
        "v2_present": cs.get("v2_present"),
        "effects": len(cs.get("effects") or []),
        "unmodeled": list(cs.get("unmodeled") or []),
        "hopt_keys": [], "triggers": [], "supply_kinds": [],
        "demand_kinds": [], "locks": list(cs.get("locks") or []),
        "has_search": False, "has_send": False, "has_draw": False,
        "has_self_ss": False, "has_tokens": False, "has_extra_normal": False,
        "has_interaction": False, "has_support": False, "has_terminal": False,
        "has_revive": False, "grave_usable": False, "hand_usable": False,
        "extra_summon_effect": False, "has_deck_ss": False,
        "normal_summonable": False, "requires_tribute": False,
        "cannot_normal_summon": False, "is_extra": bool(
            flags.get("extra_deck")),
        "is_vanilla": not flags.get("effect"),
    }
    for e in cs.get("effects") or ():
        hk = e.get("hopt_key")
        if hk and hk not in info["hopt_keys"]:
            info["hopt_keys"].append(hk)
        if e.get("trigger_like"):
            info["triggers"].append({
                "eid": e.get("eid"),
                "events": list(e.get("trigger_events") or ()),
                "subject_self": bool(e.get("trigger_subject_self")),
            })
        for d in e.get("demands") or ():
            info["demand_kinds"].append(d.get("kind"))
        for s in e.get("supplies") or ():
            k = s.get("kind")
            if k not in info["supply_kinds"]:
                info["supply_kinds"].append(k)
            zones = s.get("zones") or []
            if k in SEARCH_KINDS and any(z in ("deck", "grave") for z in zones):
                info["has_search"] = True
            if k in SEND_KINDS:
                info["has_send"] = True
            if k in ("draw",) or s.get("random"):
                info["has_draw"] = True
            if k == "tokens":
                info["has_tokens"] = True
            if k == "self_summon":
                info["has_self_ss"] = True
            if k == "summon" and "extra" in zones:
                info["extra_summon_effect"] = True
            if k == "summon" and "deck" in zones:
                info["has_deck_ss"] = True
            if k == "extra_normal_summon":
                info["has_extra_normal"] = True
            if k in TERMINAL_KINDS:
                info["has_terminal"] = True
            if k in SUPPORT_KINDS:
                info["has_support"] = True
            if k in ("interaction", "destroy", "banish", "steal",
                     "discard_effect", "to_deck"):
                info["has_interaction"] = True
                info["has_terminal"] = True
            if k == "interaction":
                info["has_support"] = True
            if k in ("summon", "self_summon") and any(
                    z in ("grave", "removed") for z in zones):
                info["has_revive"] = True
        evs = set(e.get("trigger_events") or ())
        zones = e.get("zones") or []
        if e.get("active") and "grave" in zones:
            info["grave_usable"] = True
        if e.get("trigger_like") and e.get("trigger_subject_self") and \
                ({"TO_GRAVE", "SEND_TO_GRAVE", "REMOVE"} & evs):
            info["grave_usable"] = True
        if e.get("trigger_like") and e.get("trigger_subject_self") and \
                ({"SUMMON_SUCCESS", "SPSUMMON_SUCCESS", "SPECIAL_SUMMON",
                  "FLIP_SUMMON"} & evs):
            info["hand_usable"] = True
        if e.get("active") and ("hand" in zones or
                                e.get("kind") == "quick"):
            info["hand_usable"] = True
        if e.get("trigger_like") and ({"TO_GRAVE", "SEND_TO_GRAVE", "REMOVE",
                                       "SUMMON_SUCCESS",
                                       "SPSUMMON_SUCCESS"} & evs) and \
                any(k in TERMINAL_KINDS for k in info["supply_kinds"]):
            info["has_terminal"] = True
    for lk in cs.get("locks") or ():
        if lk.get("kind") in ("cannot_special_summon", "cannot_normal_summon",
                              "cannot_activate", "cannot_attack"):
            info["has_terminal"] = True
            if lk.get("kind") == "cannot_attack" and not info["has_interaction"]:
                info["has_support"] = True
    if "不能通常召唤" in desc:
        info["cannot_normal_summon"] = True
    if flags.get("monster") and not flags.get("extra_deck") and \
            not info["cannot_normal_summon"]:
        lv = ident.get("level") or 0
        if 1 <= lv <= 4:
            info["normal_summonable"] = True
        elif lv >= 5:
            info["requires_tribute"] = True
    text = desc
    segs = [x for x in text.replace("。", "\n").split("\n") if x]
    if "翻开" in text or "随机" in text or "卡组上面" in text:
        info["has_draw"] = True
    if any(w in text for w in ("不受", "不会被", "保护", "攻击力上升",
                               "守备表示", "表示形式变更", "给对方观看")):
        info["has_support"] = True
    bad = ("不会被", "被战斗破坏", "被效果破坏", "被破坏", "破坏的场合")
    if any(("对方" in seg) and any(w in seg for w in ("无效", "破坏",
                                                     "除外", "回到手卡"))
           and not any(b in seg for b in bad) for seg in segs):
        info["has_interaction"] = True
        info["has_terminal"] = True
    if any(("以场上" in seg or "以对方场上" in seg) and
           any(w in seg for w in ("破坏", "送去墓地", "除外", "回到手卡"))
           and not any(b in seg for b in bad) for seg in segs):
        info["has_interaction"] = True
        info["has_terminal"] = True
    if flags.get("trap") and info["effects"]:
        info["has_support"] = True
    if flags.get("spell") and (flags.get("continuous") or
                               flags.get("field_spell") or
                               flags.get("equip")):
        info["has_support"] = True
    if flags.get("spell") and any(w in text for w in ("无效", "不受",
                                                       "不会被")):
        info["has_support"] = True
    if info["is_extra"] and ("对方不能" in text or "不受" in text or
                             "不会被" in text or "破坏" in text):
        info["has_terminal"] = True
        info["has_support"] = True
    if "同调召唤" in text and "抽" in text:
        info["has_support"] = True
    if "融合召唤" in text and "额外卡组" in text:
        info["extra_summon_effect"] = True
        info["has_support"] = True
    if deck is not None:
        info.update(_deck_links(cid, deck, ident, cs))
        info["search_terminal"] = _search_terminal(cs, deck)
    return info


from .static_links import (_deck_links, _filt_specific, \
                            _search_terminal)
