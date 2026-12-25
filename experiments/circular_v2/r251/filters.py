"""Filter matching and description over card metadata."""
from .filter_parse import (analyze_expr, analyze_fn, analyze_ref, consts,
                           document, empty, filter_from_spec, is_empty)
from experiments.circular_v2.r8.filter_consts import TYPE_BITS

__all__ = ["analyze_expr", "analyze_fn", "analyze_ref", "document",
           "empty", "is_empty", "filter_from_spec", "match", "describe",
           "level_of"]


def level_of(meta):
    t = int(meta.get("type") or 0)
    lv = int(meta.get("level") or 0)
    return lv & 0xFF if t & 0x1000000 else lv


def match(cid_meta, f):
    if is_empty(f):
        return True
    typ = int(cid_meta.get("type") or 0)
    for g in f.get("type_groups") or ():
        if g.get("all"):
            if (typ & g["mask"]) != g["mask"]:
                return False
        elif (typ & g["mask"]) == 0:
            return False
    race = int(cid_meta.get("race") or 0)
    attr = int(cid_meta.get("attribute") or 0)
    for g in f.get("race_groups") or ():
        if (race & g["bits"]) == 0:
            return False
    for g in f.get("attr_groups") or ():
        if (attr & g["bits"]) == 0:
            return False
    sc = int(cid_meta.get("setcode") or 0)
    lanes = []
    for i in range(4):
        lane = (sc >> (16 * i)) & 0xFFFF
        if lane:
            lanes.append(lane)
    for s in f.get("setcards") or ():
        s = int(s)
        if s < 0x1000:
            if not any((lane & 0xFFFF) == s or (lane & 0xFFF) == s
                       for lane in lanes):
                return False
        elif s not in lanes:
            return False
    cid = int(cid_meta.get("code") or cid_meta.get("id") or 0)
    for c in f.get("codes") or ():
        if cid != int(c):
            return False
    for c in f.get("not_codes") or ():
        if cid == int(c):
            return False
    for c in f.get("negated") or ():
        if isinstance(c, int) and cid == c:
            return False
        if isinstance(c, dict) and (typ & c.get("mask", 0)):
            return False
    lv = level_of(cid_meta)
    for prefix, val in (("level", lv), ("rank", lv), ("link", lv),
                        ("attack", int(cid_meta.get("atk") or 0)),
                        ("defense", int(cid_meta.get("def") or 0))):
        if f.get(prefix + "_min") is not None and val < f[prefix + "_min"]:
            return False
        if f.get(prefix + "_max") is not None and val > f[prefix + "_max"]:
            return False
        if f.get(prefix + "_eq") is not None and val != f[prefix + "_eq"]:
            return False
    if f.get("tuner") is True and not (typ & TYPE_BITS["TYPE_TUNER"]):
        return False
    if f.get("tuner") is False and (typ & TYPE_BITS["TYPE_TUNER"]):
        return False
    if f.get("wrapped") == "nontuner" and (typ & TYPE_BITS["TYPE_TUNER"]):
        return False
    if f.get("wrapped") == "tuner" and not (typ & TYPE_BITS["TYPE_TUNER"]):
        return False
    for g in f.get("or_groups") or ():
        if not match(cid_meta, g):
            return False
    return True


def describe(f):
    if is_empty(f):
        return ""
    parts = []
    for g in f.get("type_groups") or ():
        parts.append("+".join(g.get("names") or [f"0x{g['mask']:x}"]))
    for g in f.get("race_groups") or ():
        parts.append("|".join(g.get("names") or [f"0x{g['bits']:x}"]))
    for g in f.get("attr_groups") or ():
        parts.append("|".join(g.get("names") or [f"0x{g['bits']:x}"]))
    for s in f.get("setcards") or ():
        parts.append(f"set=0x{s:x}")
    for c in f.get("codes") or ():
        parts.append(f"code={c}")
    for c in f.get("not_codes") or ():
        parts.append(f"not_code={c}")
    for c in f.get("negated") or ():
        if isinstance(c, int):
            parts.append(f"not={c}")
    for key, label in (("level", "Lv"), ("rank", "Rank"), ("link", "Link"),
                       ("attack", "ATK"), ("defense", "DEF")):
        if f.get(key + "_min") is not None:
            parts.append(f"{label}>={f[key + '_min']}")
        if f.get(key + "_max") is not None:
            parts.append(f"{label}<={f[key + '_max']}")
        if f.get(key + "_eq") is not None:
            parts.append(f"{label}={f[key + '_eq']}")
    if f.get("tuner") is True:
        parts.append("tuner")
    if f.get("wrapped"):
        parts.append(f["wrapped"])
    for a in f.get("abilities") or ():
        parts.append(a)
    return " AND ".join(parts)
