"""Normalize R12 op/capability atoms into R23 supply records."""
import re

from . import effect_util as U

ACTION_KINDS = {"search", "to_hand", "special_summon", "send_to_grave",
                "draw", "damage", "create_token", "destroy", "banish",
                "to_deck", "release", "recover", "set_szone", "place_field",
                "equip", "control_change", "control_swap", "discard",
                "change_position", "normal_summon", "overlay"}

_INTERACTION_CAPS = {"negate_activation", "negate_effect", "disable_effect",
                     "disable_card", "negate_related_chain", "negate_summon",
                     "negate_attack", "negate_activate", "unnegatable_summon"}
_UTILITY_CAPS = {"level_change", "attribute_change", "grant_effect",
                 "trap_from_hand", "extra_normal_summon", "trap_same_turn"}
_LOCK_CAPS = {"restrict_special_summon", "restrict_summon", "restrict_activate",
              "restrict_release", "restrict_flip_summon", "restrict_effect"}


_NAME_MAP = {}


def _code_by_name(name):
    if not _NAME_MAP:
        import sqlite3
        from . import paths
        con = sqlite3.connect("file:%s?mode=ro" % paths.CARD_DB, uri=True)
        try:
            for cid, nm in con.execute("select id,name from texts"):
                _NAME_MAP.setdefault(nm, int(cid))
        finally:
            con.close()
    return _NAME_MAP.get(name)


def _empty_filter():
    return {"type_groups": [], "race_groups": [], "attr_groups": [],
            "setcards": [], "codes": [], "not_codes": [], "negated": [],
            "level_min": None, "level_max": None, "level_eq": None,
            "rank_min": None, "rank_max": None, "rank_eq": None,
            "link_min": None, "link_max": None, "link_eq": None,
            "attack_min": None, "attack_max": None, "attack_eq": None,
            "defense_min": None, "defense_max": None, "defense_eq": None,
            "tuner": None, "faceup": None, "locations": [],
            "abilities": [], "raw": []}


def _parse_scope(seg):
    from . import identity as ID
    from . import materials as MAT
    f = _empty_filter()
    for q in re.findall(r"「([^」]+)」", seg):
        sc = MAT._arch_to_sc(q)
        if sc is not None:
            if sc not in f["setcards"]:
                f["setcards"].append(sc)
        else:
            c = _code_by_name(q)
            if c and c not in f["codes"]:
                f["codes"].append(c)
    # OR between archetype and exact name cannot be ANDed in filter
    if f["setcards"] and f["codes"]:
        f["codes"] = []
    words = seg
    tmask = 0
    if "融合怪兽" in words:
        tmask |= ID.TYPE_FUSION
    if "同调怪兽" in words:
        tmask |= ID.TYPE_SYNCHRO
    if "超量怪兽" in words:
        tmask |= ID.TYPE_XYZ
    if "连接怪兽" in words:
        tmask |= ID.TYPE_LINK
    if "仪式怪兽" in words or "仪式魔法" in words:
        tmask |= ID.TYPE_RITUAL
    if "效果怪兽" in words:
        tmask |= ID.TYPE_EFFECT
    if "通常怪兽" in words:
        tmask |= ID.TYPE_NORMAL
    if "调整以外" in words:
        f["tuner"] = False
    elif "调整" in words:
        f["tuner"] = True
    if tmask:
        f["type_groups"].append({"mask": tmask, "names": [], "all": False})
    if "魔法·陷阱" in words or "魔法陷阱" in words:
        f["type_groups"].append({"mask": ID.TYPE_SPELL | ID.TYPE_TRAP,
                                 "names": [], "all": False})
    elif "魔法" in words and "怪兽" not in words:
        f["type_groups"].append({"mask": ID.TYPE_SPELL, "names": [],
                                 "all": False})
    elif "陷阱" in words and "怪兽" not in words:
        f["type_groups"].append({"mask": ID.TYPE_TRAP, "names": [],
                                 "all": False})
    elif "怪兽" in words:
        f["type_groups"].append({"mask": ID.TYPE_MONSTER, "names": [],
                                 "all": False})
    for en, zh in sorted(ID.RACE_ZH.items(), key=lambda kv: -len(kv[1])):
        if zh in words:
            f["race_groups"].append({"bits": {v: k for k, v in
                                              ID.RACES.items()}[en],
                                     "names": ["RACE_" + en]})
            break
    for en, zh in ID.ATTR_ZH.items():
        if zh + "属性" in words:
            f["attr_groups"].append({"bits": {v: k for k, v in
                                              ID.ATTRS.items()}[en],
                                     "names": ["ATTRIBUTE_" + en]})
            break
    m = re.search(r"(\d+)星以下", words)
    if m:
        f["level_max"] = int(m.group(1))
    m = re.search(r"(\d+)星以上", words)
    if m:
        f["level_min"] = int(m.group(1))
    m = re.search(r"(\d+)星", words)
    if m and f["level_max"] is None and f["level_min"] is None:
        f["level_eq"] = int(m.group(1))
    m = re.search(r"攻击力\s*(\d+)\s*以下", words)
    if m:
        f["attack_max"] = int(m.group(1))
    m = re.search(r"攻击力\s*(\d+)\s*以上", words)
    if m:
        f["attack_min"] = int(m.group(1))
    if U.filter_empty(f):
        return None
    return f


def _merge_missing(dst, src):
    for key in ("type_groups", "race_groups", "attr_groups", "setcards",
                "codes"):
        if not dst.get(key) and src.get(key):
            dst[key] = src[key]
    if all(dst.get(k) is None for k in ("level_min", "level_max",
                                        "level_eq")) and \
            any(src.get(k) is not None for k in ("level_min", "level_max",
                                                 "level_eq")):
        for k in ("level_min", "level_max", "level_eq"):
            dst[k] = src.get(k)
    if dst.get("tuner") is None and src.get("tuner") is not None:
        dst["tuner"] = src["tuner"]
    if all(dst.get(k) is None for k in ("attack_min", "attack_max",
                                        "attack_eq")) and \
            any(src.get(k) is not None for k in ("attack_min", "attack_max",
                                                 "attack_eq")):
        for k in ("attack_min", "attack_max", "attack_eq"):
            dst[k] = src.get(k)


def _text_fallback(desc, kind, cid=None):
    if not desc:
        return None
    sents = [s.strip() for s in re.split(r"[。\n]", desc) if s.strip()]
    keys = {"search": ("加入手卡", "加入手牌"),
            "to_hand": ("加入手卡", "加入手牌"),
            "send_to_grave": ("送去墓地",),
            "summon": ("特殊召唤",),
            "set": ("盖放",),
            "place_field": ("放置", "放")}.get(kind, ())
    if not keys:
        return None
    cand = [s for s in sents if any(k in s for k in keys)]
    if not cand:
        return None
    if kind == "search":
        cand = [s for s in cand if "卡组" in s] or cand
    sent = cand[0]
    verb = {"search": "加入手卡|加入手牌", "to_hand": "加入手卡|加入手牌",
            "send_to_grave": "送去墓地", "summon": "特殊召唤",
            "set": "盖放", "place_field": "放置|放"}.get(kind,
                                                        "加入手卡|加入手牌")
    ms = list(re.finditer(r"(?:把|选|将)(.+)(?:%s)" % verb, sent))
    seg = ms[-1].group(1) if ms else sent
    flt = _parse_scope(seg)
    zones = []
    ms = re.search(r"从([^，。]{0,40}?)(?:把|选|将|加入|特殊召唤|送去墓地|"
                   r"盖放|放置)", sent)
    src = ms.group(1) if ms else sent
    if "额外卡组" in src:
        zones.append("extra")
    if "卡组" in src and "额外卡组" not in src:
        zones.append("deck")
    if "手卡" in src or "手牌" in src:
        zones.append("hand")
    if "墓地" in src:
        zones.append("grave")
    if "除外" in src:
        zones.append("removed")
    return {"filter": flt, "zones": zones or None, "segment": seg}
