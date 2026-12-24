"""Generic card metadata from cards.cdb (no historical data)."""
import sqlite3

from .paths import CARD_DB

_META = None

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

ATTR = {1: "EARTH", 2: "WATER", 4: "FIRE", 8: "WIND", 16: "LIGHT",
        32: "DARK", 64: "DIVINE"}
RACE = {1: "WARRIOR", 2: "SPELLCASTER", 4: "FAIRY", 8: "FIEND",
        16: "ZOMBIE", 32: "MACHINE", 64: "AQUA", 128: "PYRO",
        256: "ROCK", 512: "WINGED_BEAST", 1024: "PLANT", 2048: "INSECT",
        4096: "THUNDER", 8192: "DRAGON", 16384: "BEAST",
        32768: "BEAST_WARRIOR", 65536: "DINOSAUR", 131072: "FISH",
        262144: "SEA_SERPENT", 524288: "REPTILE", 1048576: "PSYCHIC",
        2097152: "DIVINE_BEAST", 4194304: "CREATOR_GOD",
        8388608: "WYRM", 16777216: "CYBERSE", 33554432: "ILLUSION"}


def _load():
    global _META
    if _META is not None:
        return _META
    con = sqlite3.connect(str(CARD_DB))
    data = {}
    for row in con.execute(
            "select id,type,atk,def,level,race,attribute,setcode from datas"):
        data[row[0]] = row[1:]
    names, descs = {}, {}
    for row in con.execute("select id,name,desc from texts"):
        names[row[0]] = row[1] or ""
        descs[row[0]] = row[2] or ""
    con.close()
    _META = {}
    for code, (typ, atk, df, lvl, race, attr, sc) in data.items():
        _META[code] = {
            "code": code, "name": names.get(code, ""),
            "desc": descs.get(code, ""), "type": typ,
            "atk": atk if atk is not None and atk >= 0 else None,
            "def": df if df is not None and df >= 0 else None,
            "level": lvl if lvl and lvl > 0 else None,
            "race": race, "attribute": attr, "setcode": sc,
            "race_name": RACE.get(race, str(race) if race else None),
            "attr_name": ATTR.get(attr, str(attr) if attr else None),
        }
    return _META


def meta(code):
    try:
        code = int(code)
    except Exception:
        return {}
    return _load().get(code) or {}


def type_flags(code):
    t = meta(code).get("type") or 0
    return {
        "monster": bool(t & TYPE_MONSTER),
        "spell": bool(t & TYPE_SPELL),
        "trap": bool(t & TYPE_TRAP),
        "normal": bool(t & TYPE_NORMAL),
        "effect": bool(t & TYPE_EFFECT),
        "fusion": bool(t & TYPE_FUSION),
        "ritual": bool(t & TYPE_RITUAL),
        "synchro": bool(t & TYPE_SYNCHRO),
        "tuner": bool(t & TYPE_TUNER),
        "xyz": bool(t & TYPE_XYZ),
        "pendulum": bool(t & TYPE_PENDULUM),
        "link": bool(t & TYPE_LINK),
        "quickplay": bool(t & TYPE_QUICKPLAY),
        "continuous": bool(t & TYPE_CONTINUOUS),
        "equip": bool(t & TYPE_EQUIP),
        "field_spell": bool(t & TYPE_FIELD),
        "counter": bool(t & TYPE_COUNTER),
    }


def is_extra_deck(code):
    f = type_flags(code)
    return bool(f["fusion"] or f["synchro"] or f["xyz"] or f["link"])


def name(code):
    return meta(code).get("name") or f"#{code}"


def patterns(code):
    f = type_flags(code)
    m = meta(code)
    out = ["card:" + str(code)]
    if f["monster"]:
        out.append("monster")
        out.append("faceup_monster")
    if f["spell"]:
        out.append("spell")
    if f["trap"]:
        out.append("trap")
    if f["fusion"]:
        out.append("fusion")
    if f["synchro"]:
        out.append("synchro")
    if f["xyz"]:
        out.append("xyz")
    if f["link"]:
        out.append("link")
    if f["ritual"]:
        out.append("ritual")
    if f["pendulum"]:
        out.append("pendulum")
    if f["monster"]:
        if f["tuner"]:
            out.append("tuner")
        else:
            out.append("non_tuner")
    if f["normal"]:
        out.append("normal_monster")
    if f["effect"]:
        out.append("effect_monster")
    if is_extra_deck(code):
        out.append("extra_deck_monster")
    if m.get("level") and not f["xyz"] and not f["link"]:
        lv = m["level"] & 0xff
        out.append(f"level:{lv}")
        if lv <= 4:
            out.append("level_le_4")
        if lv >= 5:
            out.append("level_ge_5")
    if f["link"] and m.get("level"):
        out.append(f"link_rating:{int(m['level']) & 0xff}")
    if m.get("race_name"):
        out.append("race:" + m["race_name"])
    if m.get("attr_name"):
        out.append("attr:" + m["attr_name"])
    if f["quickplay"]:
        out.append("quickplay")
    if f["continuous"]:
        out.append("continuous")
    return out
