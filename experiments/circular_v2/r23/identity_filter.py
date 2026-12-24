"""Filter matching and Chinese description helpers for card identities."""
from .identity_data import (ATTRS, ATTR_ZH, LOC_NAMES, RACES, RACE_ZH,
                            TYPE_CONTINUOUS, TYPE_COUNTER, TYPE_EFFECT,
                            TYPE_EQUIP, TYPE_FIELD, TYPE_FUSION, TYPE_LINK,
                            TYPE_MONSTER, TYPE_NORMAL, TYPE_PENDULUM,
                            TYPE_QUICKPLAY, TYPE_RITUAL, TYPE_SPELL,
                            TYPE_SYNCHRO, TYPE_TRAP, TYPE_TUNER, TYPE_XYZ,
                            archetype_names)
from .identity_core import name


def _neg_match(ident, neg):
    if isinstance(neg, int):
        return ident["code"] == neg
    if not isinstance(neg, dict):
        return False
    nm = " ".join(neg.get("names") or []) + " " + str(neg.get("name") or "")
    bits = int(neg.get("bits") or neg.get("mask") or 0)
    t = ident["type"]
    if "RACE_" in nm or neg.get("name") == "race":
        return bool(ident["race_id"] & bits) if bits else False
    if "ATTRIBUTE_" in nm or neg.get("name") == "attr":
        return bool(ident["attr_id"] & bits) if bits else False
    if "TYPE_" in nm or neg.get("name") == "type":
        return bool(t & bits) if bits else False
    if bits:
        return bool((t & bits) or (ident["race_id"] & bits)
                    or (ident["attr_id"] & bits))
    return False


def filter_empty(f):
    if not f:
        return True
    keys = ("type_groups", "race_groups", "attr_groups", "setcards", "codes",
            "not_codes", "negated", "abilities")
    if any(f.get(k) for k in keys):
        return False
    for k in ("level_min", "level_max", "level_eq", "rank_min", "rank_max",
              "rank_eq", "link_min", "link_max", "link_eq", "attack_min",
              "attack_max", "attack_eq", "defense_min", "defense_max",
              "defense_eq"):
        if f.get(k) is not None:
            return False
    return not (f.get("tuner") is True or f.get("tuner") is False)


def match_filter(ident, f, ignore_abilities=True):
    if not f or filter_empty(f):
        return True
    t = ident["type"]
    for g in f.get("type_groups") or ():
        mask = int(g.get("mask") or 0)
        if not mask:
            continue
        ok = (t & mask) == mask if g.get("all") else bool(t & mask)
        if ok:
            break
    else:
        if f.get("type_groups"):
            return False
    for key, val in (("race_groups", ident["race_id"]),
                     ("attr_groups", ident["attr_id"])):
        groups = [g for g in f.get(key) or () if int(g.get("bits") or 0)]
        if groups and not any(int(g["bits"]) & val for g in groups):
            return False
    sc = ident["setcode"]
    sets = f.get("setcards") or []
    if sets:
        archs = [(int(sc) >> (16 * k)) & 0xFFFF for k in range(4)]
        ok = False
        for s in sets:
            s = int(s) & 0xFFFF
            for ch in archs:
                if ch == s or (s < 0x1000 and (ch & 0x0FFF) == s):
                    ok = True
                    break
            if ok:
                break
        if not ok:
            return False
    codes = [int(x) for x in (f.get("codes") or [])]
    vbase = ident.get("virtual_base")
    if codes and ident["code"] not in codes and vbase not in codes:
        return False
    if ident["code"] in [int(x) for x in f.get("not_codes") or []]:
        return False
    for neg in f.get("negated") or []:
        if _neg_match(ident, neg):
            return False
    for prefix, val in (("level", ident["level"]),
                        ("rank", ident["rank"]),
                        ("link", ident["link"]),
                        ("attack", ident["atk_raw"]),
                        ("defense", ident["def_raw"])):
        has = any(f.get(prefix + suf) is not None
                  for suf in ("_min", "_max", "_eq"))
        if not has:
            continue
        if prefix in ("level", "rank", "link") and val <= 0:
            return False
        if prefix in ("attack", "defense") and not (t & TYPE_MONSTER):
            return False
        if f.get(prefix + "_min") is not None and val < f[prefix + "_min"]:
            return False
        if f.get(prefix + "_max") is not None and val > f[prefix + "_max"]:
            return False
        if f.get(prefix + "_eq") is not None and val != f[prefix + "_eq"]:
            return False
    if f.get("tuner") is True and not (t & TYPE_TUNER):
        return False
    if f.get("tuner") is False and (t & TYPE_TUNER):
        return False
    if not ignore_abilities and f.get("abilities"):
        return False
    return True


def describe_filter_zh(f):
    if filter_empty(f):
        return "任意卡"
    parts = []
    for g in f.get("type_groups") or ():
        names = g.get("names") or []
        if names:
            parts.append("/".join(_type_zh(n) for n in names))
    for g in f.get("race_groups") or ():
        parts.append("/".join(RACE_ZH.get(n, n) for n in g.get("names") or []))
    for g in f.get("attr_groups") or ():
        parts.append("/".join(ATTR_ZH.get(n.replace("ATTRIBUTE_", ""), n)
                              for n in g.get("names") or []))
    for s in f.get("setcards") or ():
        parts.append("「%s」字段" % archetype_names(s)[0]
                     if archetype_names(s) else "setcode %s" % s)
    for c in f.get("codes") or ():
        parts.append("卡号%s" % c)
    for k, z in (("level", "星"), ("attack", "攻"), ("defense", "守")):
        if f.get(k + "_min") is not None:
            parts.append("%s≥%s" % (z, f[k + "_min"]))
        if f.get(k + "_max") is not None:
            parts.append("%s≤%s" % (z, f[k + "_max"]))
        if f.get(k + "_eq") is not None:
            parts.append("%s=%s" % (z, f[k + "_eq"]))
    if f.get("tuner") is True:
        parts.append("调整")
    if f.get("tuner") is False:
        parts.append("非调整")
    for neg in f.get("negated") or []:
        if isinstance(neg, int):
            parts.append("非%s" % name(neg))
        elif isinstance(neg, dict):
            parts.append("非" + "/".join(neg.get("names") or []))
    return "·".join(parts) if parts else "任意卡"


def _type_zh(n):
    return {"TYPE_MONSTER": "怪兽", "TYPE_SPELL": "魔法", "TYPE_TRAP": "陷阱",
            "TYPE_EFFECT": "效果怪兽", "TYPE_NORMAL": "通常怪兽",
            "TYPE_FUSION": "融合", "TYPE_SYNCHRO": "同调", "TYPE_XYZ": "超量",
            "TYPE_LINK": "连接", "TYPE_PENDULUM": "灵摆", "TYPE_TUNER": "调整",
            "TYPE_RITUAL": "仪式"}.get(n, n)


def describe_zh(ident):
    f = ident["flags"]
    bits = []
    if f["monster"]:
        kinds = [k for k in ("normal", "effect", "fusion", "ritual", "synchro",
                             "xyz", "link", "pendulum", "tuner") if f[k]]
        bits.append("/".join(_type_zh("TYPE_" + k.upper()) for k in kinds)
                    or "怪兽")
    elif f["spell"]:
        bits.append("{continuous:持续魔法,equip:装备魔法,field_spell:场地魔法,"
                    "quickplay:速攻魔法}.get" if False else "魔法")
    if f["spell"]:
        sub = [v for k, v in (("continuous", "永续"), ("equip", "装备"),
                              ("field_spell", "场地"), ("quickplay", "速攻"))
               if f[k]]
        bits[-1] = (sub[0] if sub else "通常") + "魔法"
    if f["trap"]:
        bits.append("永续陷阱" if f["continuous"] else "陷阱")
    if ident.get("attr_zh"):
        bits.append(ident["attr_zh"])
    if ident.get("race_zh"):
        bits.append(ident["race_zh"])
    if ident["link"]:
        bits.append("连接%s" % ident["link"])
    elif ident["rank"]:
        bits.append("阶级%s" % ident["rank"])
    elif ident["level"]:
        bits.append("%s星" % ident["level"])
    if ident.get("atk") is not None:
        bits.append("攻%s/守%s" % (ident["atk"], ident.get("def")))
    if ident["archetypes"]:
        bits.append("字段:" + "/".join(ident["archetypes"]))
    return " · ".join(bits)
