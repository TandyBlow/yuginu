"""Card identity projection from loaded database/virtual overlay."""
from .identity_data import (ATTRS, ATTR_ZH, LOC_NAMES, RACES, RACE_ZH,
                            TYPE_CONTINUOUS, TYPE_COUNTER, TYPE_EFFECT,
                            TYPE_EQUIP, TYPE_FIELD, TYPE_FUSION, TYPE_LINK,
                            TYPE_MONSTER, TYPE_NORMAL, TYPE_PENDULUM,
                            TYPE_QUICKPLAY, TYPE_RITUAL, TYPE_SPELL,
                            TYPE_SYNCHRO, TYPE_TRAP, TYPE_TUNER, TYPE_XYZ,
                            _LOADED, _LOCK, _VIRTUAL, _decode_level,
                            _load, _load_setnames, archetype_ids,
                            archetype_names, clear_virtual, raw,
                            register_virtual, virtual_base)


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
