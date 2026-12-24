"""Extra-deck material requirement parsing (database + text + V2 hints)."""
import re

from . import identity as ID

_ARCH_LOADED = {}


def _arch_maps():
    if _ARCH_LOADED:
        return _ARCH_LOADED
    name_to_sc, sc_to_name = {}, {}
    try:
        txt = ID.paths.STRINGS.read_text(encoding="utf-8", errors="replace")
    except OSError:
        txt = ""
    for raw in txt.splitlines():
        if not raw.startswith("!setname "):
            continue
        rest = raw[len("!setname "):]
        code_s, _, tail = rest.partition(" ")
        try:
            sc = int(code_s, 16)
        except ValueError:
            continue
        name = tail.split("\t")[0].strip()
        if name:
            name_to_sc.setdefault(name, sc & 0xFFFF)
            sc_to_name.setdefault(sc & 0xFFFF, name)
    _ARCH_LOADED.update({"name_to_sc": name_to_sc, "sc_to_name": sc_to_name})
    return _ARCH_LOADED


_RACE_WORDS = {
    "战士": "WARRIOR", "魔法师": "SPELLCASTER", "天使": "FAIRY",
    "恶魔": "FIEND", "不死": "ZOMBIE", "机械": "MACHINE", "水": "AQUA",
    "炎": "PYRO", "岩石": "ROCK", "鸟兽": "WINGED_BEAST", "植物": "PLANT",
    "昆虫": "INSECT", "雷": "THUNDER", "龙": "DRAGON", "兽战士": "BEAST_WARRIOR",
    "兽": "BEAST", "恐龙": "DINOSAUR", "鱼": "FISH", "海龙": "SEA_SERPENT",
    "爬虫类": "REPTILE", "念动力": "PSYCHIC", "幻龙": "WYRM",
    "电子界": "CYBERSE", "幻想魔": "ILLUSION", "幻神兽": "DIVINE_BEAST",
}
_ATTR_WORDS = {"地": "EARTH", "水": "WATER", "炎": "FIRE", "风": "WIND",
               "光": "LIGHT", "暗": "DARK", "神": "DIVINE"}
_RACE_NAME_TO_ID = {v: k for k, v in ID.RACES.items()}
_ATTR_NAME_TO_ID = {v: k for k, v in ID.ATTRS.items()}


def _first_line(desc):
    for line in (desc or "").replace("\r", "\n").split("\n"):
        s = line.strip()
        if s:
            return s
    return ""


def _is_card_name(token):
    try:
        return ID.raw(int(token)) is not None
    except Exception:
        return False


def _arch_to_sc(name):
    am = _arch_maps()["name_to_sc"]
    if name in am:
        return am[name]
    for k, v in am.items():
        if name and (name in k or k in name):
            return v
    return None


