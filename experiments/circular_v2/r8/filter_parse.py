"""Extract generic card-filter predicates from Lua/filter function text."""
import re

from .filter_consts import (ATTR_BITS, LOCATION_BITS, RACE_BITS, TYPE_BITS)


def _bits(text, table):
    val = 0
    names = []
    for name, bit in table.items():
        if re.search(r"\b" + name + r"\b", text):
            val |= bit
            names.append(name)
    return val, names


def analyze_filter_text(text):
    text = text or ""
    setcards = sorted({int(m.group(1), 0)
                      for m in re.finditer(r"IsSetCard\((0x[0-9a-fA-F]+|\d+)\)",
                                           text)})
    type_masks = []
    for m in re.finditer(r"(IsAllTypes?|IsType)\(([^)]*)\)", text):
        bits, names = _bits(m.group(2), TYPE_BITS)
        if names:
            type_masks.append({"mask": bits, "all": m.group(1).startswith("IsAll")})
    race_bits, _ = _bits(text, RACE_BITS)
    attr_bits, _ = _bits(text, ATTR_BITS)
    type_bits_all, _ = _bits(text, TYPE_BITS)
    link_race_bits = race_bits if "IsLinkRace" in text else 0
    link_type_bits = type_bits_all if "IsLinkType" in text else 0
    lv_max = lv_min = lv_eq = None
    m = re.search(r"IsLevelBelow\((\d+)\)", text)
    if m:
        lv_max = int(m.group(1))
    m = re.search(r"IsLevelAbove\((\d+)\)", text)
    if m:
        lv_min = int(m.group(1))
    m = (re.search(r"GetLevel\(\)\s*==\s*(\d+)", text) or
         re.search(r"IsLevel\((\d+)\)", text))
    if m:
        lv_eq = int(m.group(1))
    link_max = link_min = None
    m = re.search(r"IsLinkBelow\((\d+)\)", text)
    if m:
        link_max = int(m.group(1))
    m = re.search(r"IsLinkAbove\((\d+)\)", text)
    if m:
        link_min = int(m.group(1))
    atk_min = atk_max = atk_eq = None
    m = re.search(r"IsAttack\((\d+)\)", text)
    if m:
        atk_eq = int(m.group(1))
    m = re.search(r"IsAttackBelow\((\d+)\)", text)
    if m:
        atk_max = int(m.group(1))
    m = re.search(r"IsAttackAbove\((\d+)\)", text)
    if m:
        atk_min = int(m.group(1))
    m = re.search(r"GetBaseAttack\(\)\s*>=\s*(\d+)", text)
    if m:
        atk_min = max(atk_min or 0, int(m.group(1)))
    m = re.search(r"GetBaseAttack\(\)\s*<=\s*(\d+)", text)
    if m:
        v = int(m.group(1))
        atk_max = v if atk_max is None else min(atk_max, v)
    summon_normal = "IsSummonType(SUMMON_TYPE_NORMAL)" in text.replace(" ", "")
    seqs = [int(x) for x in re.findall(r"GetSequence\(\)\s*==\s*(\d+)", text)]
    seq_not = [int(x) for x in re.findall(r"GetSequence\(\)\s*~=\s*(\d+)", text)]
    not_codes = [int(m.group(1)) for m in
                 re.finditer(r"not\s+[\w.:]+:IsCode\((\d+)\)", text)]
    code_eq = None
    m = re.search(r"(?<!not )[\w.:]+:IsCode\((\d+)\)", text)
    if m:
        code_eq = int(m.group(1))
    locations = sorted({name for loc, name in LOCATION_BITS.items()
                        if loc in text})
    for m in re.finditer(r"IsLinkRace\(([^)]*)\)", text):
        b, _ = _bits(m.group(1), RACE_BITS)
        link_race_bits |= b
    for m in re.finditer(r"IsLinkType\(([^)]*)\)", text):
        b, _ = _bits(m.group(1), TYPE_BITS)
        link_type_bits |= b
    if "IsSynchroType" in text:
        type_masks.append({"mask": 0x2000, "all": True})
    return {
        "setcards": setcards, "type_masks": type_masks,
        "race_bits": race_bits, "attribute_bits": attr_bits,
        "link_race_bits": link_race_bits, "link_type_bits": link_type_bits,
        "level_max": lv_max, "level_min": lv_min, "level_eq": lv_eq,
        "link_max": link_max, "link_min": link_min,
        "attack_max": atk_max, "attack_min": atk_min, "attack_eq": atk_eq,
        "summon_type_normal": summon_normal,
        "sequence_eq": seqs, "sequence_ne": seq_not,
        "attribute_diff": ("GetOriginalAttribute" in text and
                           ("~=ec:GetOriginalAttribute" in text.replace(" ", "") or
                            "~=c:GetOriginalAttribute" in text.replace(" ", ""))),
        "not_self": bool(not_codes) or bool(re.search(
            r"not\s+[\w.:]+:IsCode\(id\)", text)),
        "not_codes": sorted(set(not_codes)), "code_eq": code_eq,
        "is_tuner": bool(re.search(r"\bIsTuner\b", text)),
        "is_not_tuner": bool(re.search(r"\bIsNotTuner\b", text)),
        "is_faceup": "IsFaceup(" in text, "is_facedown": "IsFacedown(" in text,
        "is_continuous_spell": "TYPE_CONTINUOUS" in text and "TYPE_SPELL" in text,
        "is_continuous_trap": "TYPE_CONTINUOUS" in text and "TYPE_TRAP" in text,
        "locations": locations, "raw_text": text,
    }


def filter_is_empty(filt):
    f = filt or {}
    keys = ("setcards", "type_masks", "race_bits", "attribute_bits",
            "link_race_bits", "link_type_bits", "level_max", "level_min",
            "level_eq", "link_max", "link_min", "attack_max", "attack_min",
            "attack_eq",
            "summon_type_normal", "sequence_eq", "not_codes",
            "code_eq", "not_self", "is_tuner", "is_not_tuner",
            "requires_non_tuner", "any_of", "is_faceup", "is_facedown",
            "is_continuous_spell", "is_continuous_trap", "attribute_diff",
            "sequence_eq", "sequence_ne")
    return not any(f.get(k) not in (None, 0, (), []) for k in keys)
