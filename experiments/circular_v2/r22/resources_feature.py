"""Resource features, effect decoding and restriction tags."""
import re
from collections import Counter

from ..r18 import v2_features as VF
from . import card_meta as CM


CN_RACE = {
    "电子界": "CYBERSE", "机械": "MACHINE", "战士": "WARRIOR",
    "魔法师": "SPELLCASTER", "龙": "DRAGON", "恶魔": "FIEND",
    "不死": "ZOMBIE", "天使": "FAIRY", "炎": "PYRO", "水": "AQUA",
    "岩石": "ROCK", "鸟兽": "WINGED_BEAST", "植物": "PLANT",
    "昆虫": "INSECT", "雷": "THUNDER", "兽": "BEAST",
    "兽战士": "BEAST_WARRIOR", "恐龙": "DINOSAUR", "鱼": "FISH",
    "海龙": "SEA_SERPENT", "爬虫类": "REPTILE", "念动力": "PSYCHIC",
    "幻龙": "WYRM", "幻神兽": "DIVINE_BEAST", "创造神": "CREATOR_GOD",
    "幻想魔族": "ILLUSION",
}


def _ss_restrict_info(code):
    desc = CM.meta(code).get("desc") or ""
    out = {"scope": "any"}
    m = re.search(r"不是([^，。；\n]+?)族怪兽", desc)
    if m:
        raw = m.group(1)
        for cn, en in CN_RACE.items():
            if raw.endswith(cn) or cn in raw:
                out["allowed_race"] = en
                out["text_fragment"] = raw + "族怪兽"
                break
    if "额外卡组" in desc:
        out["scope"] = "extra_deck"
    return out

OWN_ZONES = ("hand", "mzone", "szone", "grave", "removed", "extra", "fzone",
             "overlay")
BASE_ZONES = ("hand", "mzone", "szone", "grave", "removed", "extra", "fzone")
PUBLIC_ZONES = ("mzone", "szone", "grave", "removed", "fzone")

EFFECT_NAMES = {
    6: "cannot_activate", 20: "cannot_summon", 22: "cannot_ss",
    73: "cannot_direct_attack", 74: "direct_attack",
    85: "cannot_attack", 86: "cannot_attack_announce",
    193: "attack_all", 194: "extra_attack",
    343: "only_attack_monster", 344: "must_attack_monster",
    346: "extra_attack_monster",
}

_FEAT = {}


def feature(code):
    code = int(code) if code is not None else None
    if code is None:
        return {}
    if code not in _FEAT:
        try:
            _FEAT[code] = VF.features(code) or {}
        except Exception:
            _FEAT[code] = {}
    return _FEAT[code]


def _semantic_provs(feat):
    out = []
    for p in feat.get("provisions") or []:
        s = str(p)
        if s and not (s == s.upper() and not any(ch.islower() for ch in s)):
            out.append(s)
    return sorted(set(out))


def _feat_summary(code):
    f = feature(code)
    flags = {k: bool(v) for k, v in f.items()
             if isinstance(v, bool) and v}
    return {"provisions": _semantic_provs(f), "flags": flags}


def _raw_effects(cs, key):
    if key == "player":
        return {(int(r[0]), int(r[1])) for r in
                (cs.get("player_effects") or []) if len(r) >= 2}
    return {(fid, int(r[0]), int(r[1]))
            for fid, rows in (cs.get("monster_effects") or {}).items()
            for r in rows if len(r) >= 2}


def new_effects(before, after):
    pe = sorted(_raw_effects(after, "player") -
                _raw_effects(before, "player"))
    me = sorted(_raw_effects(after, "monster") -
                _raw_effects(before, "monster"))
    return {"player": [{"code": c, "name": EFFECT_NAMES.get(c,
                                                           f"engine_{c}")}
                       for c, _ in pe],
            "monster": [{"fid": str(f), "code": c,
                         "name": EFFECT_NAMES.get(c, f"engine_{c}")}
                        for f, c, _ in me]}


def restriction_tags(before, after, cards=None):
    tags = []
    rb = before.get("restrictions") or {}
    ra = after.get("restrictions") or {}
    for k in ("cannot_ss", "cannot_summon", "cannot_activate"):
        if ra.get(k) and not rb.get(k):
            tags.append({"kind": k, "scope": "player"})
    ne = new_effects(before, after)
    for e in ne["player"]:
        c, nm = e["code"], e["name"]
        if c == 86:
            tags.append({"kind": "attack_limit", "value": "one_attacker",
                         "engine_code": 86})
        elif c == 85:
            tags.append({"kind": "player_cannot_attack", "engine_code": 85})
        elif c == 73:
            tags.append({"kind": "cannot_direct_attack", "engine_code": 73})
        elif c == 74:
            tags.append({"kind": "direct_attack", "engine_code": 74})
        elif c in (194, 346):
            tags.append({"kind": "extra_attack", "engine_code": c})
        elif c == 193:
            tags.append({"kind": "attack_all", "engine_code": 193})
        elif c in (343, 344, 346):
            tags.append({"kind": nm, "engine_code": c})
        elif c in (6, 20, 22):
            tags.append({"kind": nm, "engine_code": c})
    for e in ne["monster"]:
        if e["code"] in (85, 86, 73, 74, 194, 346, 343, 344):
            tags.append({"kind": e["name"], "scope": "monster",
                         "fid": e["fid"], "engine_code": e["code"]})
    for code in sorted(set(cards or [])):
        f = feature(code)
        if f.get("ss_restrict"):
            tag = {"kind": "special_summon_restriction", "source": code}
            tag.update(_ss_restrict_info(code))
            tags.append(tag)
        if f.get("attack_announce_restrict"):
            tags.append({"kind": "attack_limit", "value": "one_attacker",
                         "source": code})
        if f.get("cannot_attack"):
            tags.append({"kind": "cannot_attack", "source": code})
        if f.get("cannot_direct_attack"):
            tags.append({"kind": "cannot_direct_attack", "source": code})
        if f.get("extra_attack"):
            tags.append({"kind": "extra_attack", "source": code})
        if f.get("direct_attack"):
            tags.append({"kind": "direct_attack", "source": code})
    merged = []
    for t in tags:
        k = (t.get("kind"), t.get("value"), t.get("scope"))
        hit = next((m for m in merged
                    if (m.get("kind"), m.get("value"), m.get("scope")) == k
                    and not (m.get("engine_code") and
                             t.get("engine_code") and
                             m.get("engine_code") != t.get("engine_code"))),
                   None)
        if hit is not None:
            for kk, vv in t.items():
                if vv is not None and kk not in hit:
                    hit[kk] = vv
        else:
            merged.append(dict(t))
    return merged
