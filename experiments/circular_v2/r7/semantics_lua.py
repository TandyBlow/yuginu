"""Generic Lua/V2 semantic parsing helpers (no card-specific cases)."""
import re

from .semantics_ast import (BLOCK_END, BLOCK_START, LOCATIONS, TYPE_BITS,
                             ast_consts, find_calls, referenced_funcs,
                             split_top_args)


def extract_functions(lua_text):
    lines = lua_text.splitlines()
    funcs = {}
    i = 0
    while i < len(lines):
        m = re.match(r"\s*function\s+([\w.:]+)\s*\(", lines[i])
        if not m:
            i += 1
            continue
        name = m.group(1)
        buf = [lines[i]]
        depth = len(BLOCK_START.findall(lines[i])) - len(BLOCK_END.findall(lines[i]))
        i += 1
        while i < len(lines) and depth > 0:
            buf.append(lines[i])
            depth += (len(BLOCK_START.findall(lines[i]))
                      - len(BLOCK_END.findall(lines[i])))
            i += 1
        funcs[name] = "\n".join(buf)
    return funcs


def type_mask_from_text(text):
    masks = []
    for m in re.finditer(r"(IsAllTypes?|IsType)\(([^)]*)\)", text):
        fn, expr = m.group(1), m.group(2)
        bits = 0
        ok = False
        for name, bit in TYPE_BITS.items():
            if name in expr:
                bits |= bit
                ok = True
        if ok:
            masks.append({"mask": bits, "all": fn.startswith("IsAll")})
    return masks


def analyze_filter_text(text):
    setcards = set()
    for m in re.finditer(r"IsSetCard\((0x[0-9a-fA-F]+|\d+)\)", text):
        setcards.add(int(m.group(1), 0))
    types = type_mask_from_text(text)
    level_max = level_min = None
    m = re.search(r"IsLevelBelow\((\d+)\)", text)
    if m:
        level_max = int(m.group(1))
    m = re.search(r"IsLevelAbove\((\d+)\)", text)
    if m:
        level_min = int(m.group(1))
    seqs = [int(x) for x in re.findall(r"GetSequence\(\)\s*==\s*(\d+)", text)]
    seq_not = [int(x) for x in re.findall(r"GetSequence\(\)\s*~=\s*(\d+)", text)]
    locations = []
    for loc in LOCATIONS:
        if loc in text:
            locations.append(loc)
    return {
        "setcards": sorted(setcards),
        "type_masks": types,
        "level_max": level_max, "level_min": level_min,
        "sequence_eq": seqs, "sequence_ne": seq_not,
        "attribute_diff": ("GetOriginalAttribute" in text and
                           ("~=ec:GetOriginalAttribute" in text or
                            "&attr==0" in text or "attr==" in text)),
        "not_self": bool(re.search(r"not\s+\w+:IsCode\(id\)", text)),
        "is_tuner": "IsTuner(" in text,
        "is_faceup": "IsFaceup(" in text,
        "locations": locations,
        "is_continuous_spell": "TYPE_CONTINUOUS" in text and "TYPE_SPELL" in text,
        "is_continuous_trap": "TYPE_CONTINUOUS" in text and "TYPE_TRAP" in text,
        "raw_text": text,
    }


def parse_procedure(lua_text, funcs):
    proc = {"method": None}
    for call_name in ("aux.AddSynchroProcedure", "aux.AddSynchroMixProcedure",
                      "aux.AddXyzProcedure", "aux.AddLinkProcedure",
                      "Fusion.AddProcMix"):
        calls = find_calls(lua_text, [call_name])
        if not calls:
            continue
        name, args, _ = calls[0]
        proc["method"] = name.rsplit(".", 1)[-1].replace("Add", "").replace("Procedure", "").lower()
        proc["args"] = args
        if "Synchro" in name:
            proc["min_materials"] = 2
            non_tuner = "any"
            text_args = " ".join(args)
            if "NonTuner(nil)" in text_args or "NonTuner()" in text_args:
                non_tuner = "any"
            elif "IsSynchroType" in text_args or "TYPE_SYNCHRO" in text_args:
                non_tuner = "synchro"
            else:
                for a in args:
                    for fn in referenced_funcs([a], funcs):
                        ft = funcs[fn]
                        if "GetSequence()==2" in ft.replace(" ", ""):
                            proc["matfilter_center_or_tuner"] = True
                            if "IsTuner" in ft:
                                proc["matfilter_tuner"] = True
                        if "IsSynchroType" in ft:
                            non_tuner = "synchro"
            proc["non_tuner"] = non_tuner
            nums = [int(a) for a in args if a.isdigit()]
            if "Mix" in name and nums:
                proc["min_materials"] = max(2, nums[-2] if len(nums) >= 2 else nums[-1])
            elif nums:
                proc["min_materials"] = max(2, 1 + nums[-1])
        elif "Xyz" in name:
            nums = [int(a) for a in args if a.isdigit()]
            proc["min_materials"] = nums[-1] if nums else 2
        elif "Link" in name:
            proc["min_materials"] = 1
        return proc
    return proc
