"""Static card identity from cards.cdb + setcode names from strings.conf."""
import sqlite3
import threading

from . import paths

TYPE_MONSTER = 0x1
TYPE_SPELL = 0x2
TYPE_TRAP = 0x4
TYPE_NORMAL = 0x10
TYPE_EFFECT = 0x20
TYPE_FUSION = 0x40
TYPE_RITUAL = 0x80
TYPE_SYNCHRO = 0x2000
TYPE_TUNER = 0x1000
TYPE_XYZ = 0x800000
TYPE_PENDULUM = 0x1000000
TYPE_LINK = 0x4000000
TYPE_QUICKPLAY = 0x10000
TYPE_CONTINUOUS = 0x20000
TYPE_EQUIP = 0x40000
TYPE_FIELD = 0x80000
TYPE_COUNTER = 0x100000

ATTRS = {1: "EARTH", 2: "WATER", 4: "FIRE", 8: "WIND", 16: "LIGHT",
         32: "DARK", 64: "DIVINE"}
ATTR_ZH = {"EARTH": "地", "WATER": "水", "FIRE": "炎", "WIND": "风",
           "LIGHT": "光", "DARK": "暗", "DIVINE": "神"}
RACES = {1: "WARRIOR", 2: "SPELLCASTER", 4: "FAIRY", 8: "FIEND",
         16: "ZOMBIE", 32: "MACHINE", 64: "AQUA", 128: "PYRO",
         256: "ROCK", 512: "WINGED_BEAST", 1024: "PLANT", 2048: "INSECT",
         4096: "THUNDER", 8192: "DRAGON", 16384: "BEAST",
         32768: "BEAST_WARRIOR", 65536: "DINOSAUR", 131072: "FISH",
         262144: "SEA_SERPENT", 524288: "REPTILE", 1048576: "PSYCHIC",
         2097152: "DIVINE_BEAST", 4194304: "CREATOR_GOD",
         8388608: "WYRM", 16777216: "CYBERSE", 33554432: "ILLUSION"}
RACE_ZH = {"WARRIOR": "战士族", "SPELLCASTER": "魔法师族", "FAIRY": "天使族",
           "FIEND": "恶魔族", "ZOMBIE": "不死族", "MACHINE": "机械族",
           "AQUA": "水族", "PYRO": "炎族", "ROCK": "岩石族",
           "WINGED_BEAST": "鸟兽族", "PLANT": "植物族", "INSECT": "昆虫族",
           "THUNDER": "雷族", "DRAGON": "龙族", "BEAST": "兽族",
           "BEAST_WARRIOR": "兽战士族", "DINOSAUR": "恐龙族", "FISH": "鱼族",
           "SEA_SERPENT": "海龙族", "REPTILE": "爬虫类族", "PSYCHIC": "念动力族",
           "DIVINE_BEAST": "幻神兽族", "CREATOR_GOD": "创造神族",
           "WYRM": "幻龙族", "CYBERSE": "电子界族", "ILLUSION": "幻想魔族"}
LOC_NAMES = {"HAND": "手卡", "MZONE": "怪兽区", "ONFIELD": "场上",
             "SZONE": "魔陷区", "GRAVE": "墓地", "DECK": "卡组",
             "EXTRA": "额外卡组", "REMOVED": "除外", "FZONE": "场地区",
             "PZONE": "灵摆区"}

_LOCK = threading.Lock()
_LOADED = {}
_VIRTUAL = {}


def _load_setnames():
    out = {}
    try:
        for raw in paths.STRINGS.read_text(encoding="utf-8",
                                          errors="replace").splitlines():
            if not raw.startswith("!setname "):
                continue
            rest = raw[len("!setname "):]
            code_s, _, tail = rest.partition(" ")
            try:
                code = int(code_s, 16)
            except ValueError:
                continue
            name = tail.split("\t")[0].strip()
            if name:
                out[code & 0xFFFF] = name
    except OSError:
        pass
    return out


def _load():
    with _LOCK:
        if _LOADED:
            return _LOADED
        con = sqlite3.connect(str(paths.CARD_DB))
        con.text_factory = bytes
        rows = con.execute(
            "select d.id,d.alias,d.type,d.atk,d.def,d.level,d.race,"
            "d.attribute,d.setcode,t.name,t.desc from datas d "
            "join texts t on d.id=t.id").fetchall()
        con.close()
        setnames = _load_setnames()
        cards = {}
        for r in rows:
            dec = lambda x: x.decode("utf-8", "replace") if isinstance(x, bytes) else (x or "")
            cid = int(r[0])
            cards[cid] = {
                "code": cid, "alias": int(r[1] or 0), "type": int(r[2] or 0),
                "atk_raw": int(r[3] or 0), "def_raw": int(r[4] or 0),
                "level_raw": int(r[5] or 0), "race_id": int(r[6] or 0),
                "attr_id": int(r[7] or 0), "setcode": int(r[8] or 0),
                "name": dec(r[9]), "desc": dec(r[10]),
            }
        _LOADED.update({"cards": cards, "setnames": setnames})
        return _LOADED


def register_virtual(vid, base_cid, overlay=None, desc=None, name=None):
    """Register an in-memory identity overlay; never touches cards.cdb."""
    vid = int(vid)
    _VIRTUAL[vid] = {"base": int(base_cid), "overlay": dict(overlay or {}),
                     "desc": desc, "name": name}
    return vid


def virtual_base(code):
    e = _VIRTUAL.get(int(code))
    return e["base"] if e else None


def clear_virtual():
    _VIRTUAL.clear()


def raw(code):
    return _load()["cards"].get(int(code))


def _decode_level(c):
    t = c["type"]
    lv = c["level_raw"]
    if t & TYPE_LINK:
        return 0, 0, lv & 0xFF
    if t & TYPE_XYZ:
        return 0, lv & 0xFF, 0
    if t & TYPE_PENDULUM:
        return lv & 0xFF, 0, 0
    if t & (TYPE_FUSION | TYPE_SYNCHRO | TYPE_RITUAL):
        return lv & 0xFF, 0, 0
    if t & TYPE_MONSTER:
        return lv & 0xFF, 0, 0
    return 0, 0, 0


def archetype_ids(setcode):
    return [sc for k in range(4)
            if (sc := (int(setcode) >> (16 * k)) & 0xFFFF)]


def archetype_names(setcode):
    sn = _load()["setnames"]
    return [sn.get(x, "0x%x" % x) for x in archetype_ids(setcode)]


def identity(code, overlay=None):
    ventry = _VIRTUAL.get(int(code)) if overlay is None else None
    if ventry:
        c = raw(ventry["base"]) or {
            "code": ventry["base"], "alias": 0, "type": 0, "atk_raw": 0,
            "def_raw": 0, "level_raw": 0, "race_id": 0, "attr_id": 0,
            "setcode": 0, "name": "#%s" % ventry["base"], "desc": ""}
        c = dict(c)
        c["code"] = int(code)
        for k, v in ventry["overlay"].items():
            if k in ("type", "atk_raw", "def_raw", "level_raw", "race_id",
                     "attr_id", "setcode", "name", "desc", "alias"):
                c[k] = v
        if ventry["name"] is not None:
            c["name"] = ventry["name"]
        if ventry["desc"] is not None:
            c["desc"] = ventry["desc"]
        overlay = {"virtual": True}
    else:
        c = raw(code)
    if c is None and not overlay:
        fl = {k: False for k in (
            "monster", "spell", "trap", "normal", "effect", "fusion",
            "ritual", "synchro", "tuner", "xyz", "pendulum", "link",
            "quickplay", "continuous", "equip", "field_spell", "counter",
            "extra_deck", "vanilla")}
        return {"code": int(code), "name": "#%s" % code, "desc": "",
                "alias": 0, "missing": True, "type": 0, "flags": fl,
                "race_id": 0, "race": "0", "race_zh": "", "attr_id": 0,
                "attr": "0", "attr_zh": "", "setcode": 0,
                "archetypes": [], "archetype_ids": [], "level": 0,
                "rank": 0, "link": 0, "atk": None, "def": None,
                "atk_raw": -1, "def_raw": -1, "scale_left": None,
                "scale_right": None, "link_arrows": None, "overlay": False,
                "name_key": "#%s" % code, "virtual_base": None}
    if c is None:
        c = {"code": int(code), "alias": 0, "type": 0, "atk_raw": 0,
             "def_raw": 0, "level_raw": 0, "race_id": 0, "attr_id": 0,
             "setcode": 0, "name": "#%s" % code, "desc": ""}
    c = dict(c)
    if overlay:
        for k, v in overlay.items():
            if k in ("type", "atk_raw", "def_raw", "level_raw", "race_id",
                     "attr_id", "setcode", "name", "desc", "alias"):
                c[k] = v
    t = int(c["type"])
    lv, rk, lk = _decode_level(c)
    flags = {
        "monster": bool(t & TYPE_MONSTER), "spell": bool(t & TYPE_SPELL),
        "trap": bool(t & TYPE_TRAP), "normal": bool(t & TYPE_NORMAL),
        "effect": bool(t & TYPE_EFFECT), "fusion": bool(t & TYPE_FUSION),
        "ritual": bool(t & TYPE_RITUAL), "synchro": bool(t & TYPE_SYNCHRO),
        "tuner": bool(t & TYPE_TUNER), "xyz": bool(t & TYPE_XYZ),
        "pendulum": bool(t & TYPE_PENDULUM), "link": bool(t & TYPE_LINK),
        "quickplay": bool(t & TYPE_QUICKPLAY),
        "continuous": bool(t & TYPE_CONTINUOUS),
        "equip": bool(t & TYPE_EQUIP), "field_spell": bool(t & TYPE_FIELD),
        "counter": bool(t & TYPE_COUNTER),
    }
    flags["extra_deck"] = bool(flags["fusion"] or flags["synchro"]
                               or flags["xyz"] or flags["link"])
    flags["vanilla"] = bool(flags["normal"] and not flags["effect"]
                            and flags["monster"])
    sc = int(c["setcode"])
    atk = c["atk_raw"] if c["atk_raw"] >= 0 else None
    df = c["def_raw"] if c["def_raw"] >= 0 else None
    return {
        "code": int(c["code"]), "name": c["name"], "desc": c["desc"],
        "alias": int(c["alias"]), "name_key": c["name"].strip(),
        "type": t, "flags": flags, "race_id": int(c["race_id"]),
        "race": RACES.get(int(c["race_id"]), str(c["race_id"])),
        "race_zh": RACE_ZH.get(RACES.get(int(c["race_id"]), ""), ""),
        "attr_id": int(c["attr_id"]),
        "attr": ATTRS.get(int(c["attr_id"]), str(c["attr_id"])),
        "attr_zh": ATTR_ZH.get(ATTRS.get(int(c["attr_id"]), ""), ""),
        "setcode": sc, "archetype_ids": archetype_ids(sc),
        "archetypes": archetype_names(sc),
        "level": lv, "rank": rk, "link": lk,
        "scale_left": (int(c["level_raw"]) >> 24) & 0xFF
        if t & TYPE_PENDULUM else None,
        "scale_right": (int(c["level_raw"]) >> 16) & 0xFF
        if t & TYPE_PENDULUM else None,
        "link_arrows": int(c["def_raw"]) if t & TYPE_LINK else None,
        "atk": atk, "def": df, "atk_raw": int(c["atk_raw"]),
        "def_raw": int(c["def_raw"]), "overlay": bool(overlay),
        "virtual_base": ventry["base"] if ventry else None,
    }


def name(code):
    return identity(code)["name"]


def name_key(code):
    return identity(code)["name_key"]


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
    if sets and not any((sc & s) == s or (sc & 0xFFFF) == (s & 0xFFFF)
                        for s in sets):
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
