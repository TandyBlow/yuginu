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
