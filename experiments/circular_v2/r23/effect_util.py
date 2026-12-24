"""Helpers for normalizing R12 effect atoms into R23 semantics."""
import re

from . import identity as ID

ZONE_MAP = {
    "LOCATION_HAND": ["hand"], "LOCATION_MZONE": ["mzone"],
    "LOCATION_SZONE": ["szone"], "LOCATION_GRAVE": ["grave"],
    "LOCATION_DECK": ["deck"], "LOCATION_EXTRA": ["extra"],
    "LOCATION_REMOVED": ["removed"], "LOCATION_FZONE": ["fzone"],
    "LOCATION_PZONE": ["pzone"], "LOCATION_ONFIELD": ["mzone", "szone"],
    "LOCATION_ALL": ["hand", "mzone", "szone", "grave", "deck", "extra",
                     "removed", "fzone", "pzone"],
}
ALL_FIELD = ("mzone", "szone", "fzone")


def zones_from(locs):
    out = []
    for loc in locs or ():
        if not isinstance(loc, str):
            continue
        for part in re.split(r"[+,|]", loc):
            part = part.strip()
            if not part:
                continue
            if part in ZONE_MAP:
                for z in ZONE_MAP[part]:
                    if z not in out:
                        out.append(z)
            else:
                nm = part.replace("LOCATION_", "").lower()
                if nm in ("hand", "mzone", "szone", "grave", "deck", "extra",
                          "removed", "fzone", "pzone") and nm not in out:
                    out.append(nm)
    return out


def norm_owner(owner, default="self"):
    if owner in ("self", "player", "you"):
        return "self"
    if owner in ("opponent", "opp", "other"):
        return "opp"
    if owner in ("any", "both"):
        return "any"
    if owner in ("unknown", None):
        return default
    return default


def filter_empty(f):
    if not f:
        return True
    for k in ("type_groups", "race_groups", "attr_groups", "setcards",
              "codes", "not_codes", "negated", "abilities"):
        if f.get(k):
            return False
    for k in ("level_min", "level_max", "level_eq", "rank_min", "rank_max",
              "rank_eq", "link_min", "link_max", "link_eq", "attack_min",
              "attack_max", "attack_eq", "defense_min", "defense_max",
              "defense_eq"):
        if f.get(k) is not None:
            return False
    return f.get("tuner") is None


def filter_sig(f):
    if not f:
        return ()
    keys = ("type_groups", "race_groups", "attr_groups", "setcards", "codes",
            "negated", "level_eq", "level_min", "level_max", "rank_eq",
            "tuner")
    return tuple((k, str(f.get(k))) for k in keys if f.get(k) not in (None, [],
                                                                     False))


def text_count(desc, unit="张", default=1, unlimited="最多"):
    if not desc:
        return default
    m = re.search(r"(?:抽|选|把|将|丢弃|送去|特殊召唤|加入手卡|盖放|破坏|除外)?\s*"
                  r"(\d+)\s*" + unit, desc)
    if m:
        return int(m.group(1))
    return default


def text_max_count(desc, default=1):
    if not desc:
        return default
    m = re.search(r"最多\s*(\d+)\s*(?:只|张)", desc)
    if m:
        return int(m.group(1))
    return default


def text_damage(desc):
    if not desc:
        return None
    m = re.search(r"给与对方\s*(\d+)\s*(?:点)?伤害", desc)
    if m:
        return int(m.group(1))
    m = re.search(r"(\d+)\s*(?:点)?伤害", desc)
    return int(m.group(1)) if m else None


def text_lp_cost(desc):
    if not desc:
        return None
    m = re.search(r"支付\s*(\d+)\s*(?:点)?基本分", desc)
    return int(m.group(1)) if m else None


def contains_any_desc(desc, words):
    desc = desc or ""
    return any(w in desc for w in words)


def effect_zones(ident, kind, self_locs, ranges, desc):
    zs = zones_from(self_locs)
    for r in ranges or ():
        for z in zones_from([r]):
            if z not in zs:
                zs.append(z)
    flags = ident.get("flags") or {}
    if zs:
        if flags.get("spell") and kind in ("activate", "ignition", "quick",
                                           "field", "continuous"):
            if set(zs) <= {"szone", "fzone"} and "hand" not in zs:
                zs.append("hand")
        return zs
    if not zs:
        if flags.get("spell"):
            zs = ["hand", "szone"]
        elif flags.get("trap"):
            zs = ["szone"]
        elif kind in ("activate",):
            zs = ["hand", "szone"] if flags.get("spell") else ["szone"]
        elif kind in ("ignition", "quick", "trigger_optional",
                      "trigger_forced"):
            zs = ["mzone"]
        elif kind in ("field", "continuous", "single"):
            zs = ["mzone"]
        else:
            zs = ["mzone"]
    if flags.get("spell") and kind in ("activate", "ignition", "quick"):
        for z in ("hand", "szone"):
            if z not in zs:
                zs.append(z)
    # Hand traps / quick effects explicitly used from hand.
    if flags.get("monster") and kind == "quick" and \
            contains_any_desc(desc, ("丢弃这张卡", "把手卡的这张卡", "手卡的这张卡",
                                     "这张卡从手卡", "从手卡丢弃这张卡")):
        if "hand" not in zs:
            zs.append("hand")
    if flags.get("monster") and kind == "field" and \
            contains_any_desc(desc, ("从手卡特殊召唤", "从手卡把这张卡",
                                     "这张卡可以从手卡")):
        if "hand" not in zs:
            zs.append("hand")
    return zs


def required_zones_in_desc(desc):
    d = desc or ""
    out = []
    if "自己场上" in d or "自己场上的" in d:
        out.append("mzone")
    return out


def card_is_activate_kind(kind):
    return kind in ("activate", "ignition", "quick", "trigger_optional",
                    "trigger_forced")


def is_trap_activation(ident, kind):
    return bool(ident.get("flags", {}).get("trap")) and kind in (
        "activate", "quick", "trigger_optional", "trigger_forced")
