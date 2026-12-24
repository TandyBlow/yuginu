"""Post-process supply records and emit capability-derived supplies."""
import re

from . import effect_util as U
from .effect_supply_scope import (_INTERACTION_CAPS, _LOCK_CAPS,
                                  _UTILITY_CAPS, _merge_missing,
                                  _text_fallback)


def _post_process_supplies(supplies, eff, desc, cid):
    if "当作装备魔法卡" in desc and any(s.get("kind") == "equip"
                                       for s in supplies):
        supplies = [s for s in supplies if s.get("kind") != "send_to_grave"]
    if any(w in desc for w in ("通常召唤最多", "追加通常召唤",
                               "可以进行通常召唤", "通常召唤的次数")):
        if not any(s.get("kind") == "extra_normal_summon" for s in supplies):
            m = re.search(r"通常召唤最多\s*(\d+)\s*次", desc)
            supplies.append({"kind": "extra_normal_summon", "owner": "self",
                             "count": int(m.group(1)) if m else 1,
                             "alt": None, "text_fallback": True,
                             "filter": {}, "zones": []})
    for s in supplies:
        if s.get("kind") == "to_hand" and eff.get("trigger_subject_self") and \
                ("这张卡加入手卡" in desc or "那张卡加入手卡" in desc
                 or "此卡加入手卡" in desc):
            f = dict(s.get("filter") or {})
            f.update({"codes": [cid], "setcards": [], "type_groups": [],
                      "race_groups": [], "attr_groups": [],
                      "level_min": None, "level_max": None,
                      "level_eq": None, "tuner": None})
            s["filter"] = f
            zs = eff.get("zones") or []
            if any(z in ("grave", "removed") for z in zs):
                s["zones"] = [z for z in ("grave", "removed") if z in zs]
            s["self_return"] = True
    for s in supplies:
        k = s.get("kind")
        if k in ("search", "to_hand", "send_to_grave", "summon", "set",
                 "place_field"):
            zs = set(s.get("zones") or [])
            if s.get("self_return"):
                continue
            if k == "to_hand" and zs & {"removed", "mzone", "szone"}:
                continue
            if k == "search" and zs and "deck" not in zs:
                continue
            fb = _text_fallback(desc, k, cid)
            if fb:
                if U.filter_empty(s.get("filter") or {}):
                    if fb.get("filter"):
                        s["filter"] = fb["filter"]
                elif fb.get("filter"):
                    _merge_missing(s["filter"], fb["filter"])
                if fb.get("zones") and k in ("search", "to_hand",
                                             "send_to_grave", "summon"):
                    tz = fb["zones"]
                    if k == "to_hand" and ("墓地" in tz or "deck" in tz) and \
                            "deck" in tz:
                        s["zones"] = [z for z in ("deck", "grave", "hand")
                                      if z in tz] or s["zones"]
                    elif k in ("search", "send_to_grave") and "deck" in tz:
                        if "deck" not in (s.get("zones") or []):
                            s["zones"] = list(s.get("zones") or []) + ["deck"]
                    elif k == "summon" and tz:
                        s["zones"] = list(tz)
                s["text_fallback"] = True
    if any(w in desc for w in ("通常陷阱卡在盖放的回合发动",
                               "盖放的回合也能发动",
                               "盖放的回合直接发动",
                               "在盖放的回合发动")) and not any(
            s.get("kind") == "trap_same_turn" for s in supplies):
        supplies.append({"kind": "trap_same_turn", "owner": "self",
                         "count": 1, "alt": None, "text_fallback": True,
                         "filter": {}, "zones": []})
    return supplies


def _interaction_fallback(b, desc, kind):
    if any(s.get("kind") == "interaction" for s in b.supplies):
        return
    inter = any(w in desc for w in (
        "那个效果无效", "那个发动无效", "效果无效", "发动无效",
        "效果直到回合结束时无效", "效果直到回合结束无效",
        "双方不能从卡组", "对方不能从卡组", "不能把卡加入手卡",
        "不能攻击宣言", "效果无效化"))
    if "对方把怪兽特殊召唤" in desc and "抽" in desc:
        inter = True
    if inter and kind in ("quick", "trigger_optional", "trigger_forced",
                          "activate", "field", "continuous",
                          "single", "ignition"):
        b.add({"kind": "interaction", "type": "disable_effect",
               "owner": "self", "filter": {}, "count": 1, "alt": None,
               "text_fallback": True,
               "needs_window": kind in ("quick", "trigger_optional",
                                        "trigger_forced")})


def _emit_caps(b, caps, kind, meta, eff, passive):
    cap_names = []
    for p in caps:
        nm = p.get("name")
        if not nm:
            continue
        cap_names.append(nm)
        if nm == "self_special_summon":
            if not any(s["kind"] == "self_summon" for s in b.supplies):
                b.add({"kind": "self_summon", "filter": {}, "owner": "self",
                       "count": 1, "alt": None, "from_self": True,
                       "activation_zones": U.zones_from(
                           meta.get("self_locs") or []) or
                       [z for z in (eff.get("ranges") or [])]})
        elif nm == "extra_normal_summon":
            b.add({"kind": "extra_normal_summon", "filter": {},
                   "owner": "self", "count": 1, "alt": None,
                   "passive": passive})
        elif nm == "trap_same_turn":
            b.add({"kind": "trap_same_turn", "filter": {}, "owner": "self",
                   "count": 1, "alt": None, "passive": passive})
        elif nm in _INTERACTION_CAPS:
            b.add({"kind": "interaction", "type": nm, "owner": "self",
                   "filter": {}, "count": 1, "alt": None,
                   "passive": passive})
        elif nm in _UTILITY_CAPS:
            b.add({"kind": "utility", "type": nm, "owner": "self",
                   "filter": {}, "count": 1, "alt": None,
                   "passive": passive})
        elif nm in _LOCK_CAPS:
            continue  # locks handled from raw V2 extraction
        elif nm in ("restrict_attack", "grant_effect"):
            b.add({"kind": "utility", "type": nm, "owner": "self",
                   "filter": {}, "count": 1, "alt": None,
                   "passive": passive})
        else:
            b.unmodeled.append({"kind": "cap:" + str(nm),
                                "span": p.get("span")})
    return cap_names


def _apply_passive(supplies, kind, passive):
    for s in supplies:
        if s["kind"] not in ("self_summon", "draw", "damage", "interaction",
                             "utility", "tokens", "recover"):
            if passive and kind in ("field", "continuous"):
                s.setdefault("passive", True)
