"""Raw-Lua semantic extraction: effect blocks, self-summon proc, locks."""
import re

from ..r7.semantics_lua import extract_functions
from .effect_common import build_effect_fact, resolve_text
from .locks import extract_locks, lock_from_effect_text
from .procedure import parse_procedure

CREATE_RE = re.compile(r"^\s*local\s+(\w+)\s*=\s*Effect\.CreateEffect\(")
CLONE_RE = re.compile(r"^\s*local\s+(\w+)\s*=\s*(\w+):Clone\(")
REG_RE = re.compile(r"RegisterEffect\(\s*(\w+)")


def _extract_call(text, name):
    m = re.search(re.escape(name) + r"\s*\(", text)
    if not m:
        return ""
    i, depth = m.end(), 1
    while i < len(text) and depth > 0:
        if text[i] == "(":
            depth += 1
        elif text[i] == ")":
            depth -= 1
        i += 1
    return text[m.end():i - 1]


def _effect_blocks(initial_text):
    lines = initial_text.splitlines()
    blocks = {}
    order = []
    i = 0
    while i < len(lines):
        m = CREATE_RE.match(lines[i]) or CLONE_RE.match(lines[i])
        if not m:
            i += 1
            continue
        var = m.group(1)
        base = m.group(2) if m.re is CLONE_RE else None
        collected = [lines[i]]
        j = i + 1
        while j < len(lines):
            collected.append(lines[j])
            if REG_RE.search(lines[j]) and re.search(
                    r"RegisterEffect\(\s*" + re.escape(var) + r"\b", lines[j]):
                break
            j += 1
        text = "\n".join(collected)
        if base and base in blocks:
            text = blocks[base] + "\n" + text
        blocks[var] = text
        if var not in order:
            order.append(var)
        i = j + 1
    return [(var, blocks[var]) for var in order]


def _parse_block(var, block, funcs):
    type_arg = _extract_call(block, "SetType")
    types = re.findall(r"EFFECT_TYPE_[A-Z0-9_]+", type_arg)
    codes = []
    setcodes = re.findall(r"SetCode\(([^)]*)\)", block)
    if setcodes:
        codes.extend(re.findall(r"EVENT_[A-Z0-9_]+", setcodes[-1]))
        codes.extend(re.findall(r"\bPHASE_[A-Z0-9_]+", setcodes[-1]))
    for arg in setcodes:
        for tok in re.findall(r"EFFECT_[A-Z0-9_]+", arg):
            if tok in ("EFFECT_SPSUMMON_PROC", "EFFECT_UPDATE_LEVEL",
                       "EFFECT_NONTUNER", "EFFECT_CANNOT_SPECIAL_SUMMON",
                       "EFFECT_EXTRA_LINK_MATERIAL",
                       "EFFECT_SPSUMMON_CONDITION"):
                codes.append(tok)
    ranges = re.findall(r"LOCATION_[A-Z]+", _extract_call(block, "SetRange"))
    props = re.findall(r"EFFECT_FLAG_[A-Z0-9_]+", _extract_call(block, "SetProperty"))
    cats = re.findall(r"CATEGORY_[A-Z0-9_]+", _extract_call(block, "SetCategory"))
    desc_arg = _extract_call(block, "SetDescription")
    desc_idx = None
    m = re.search(r"Stringid\(\s*[^,]+,\s*(\d+)\s*\)", desc_arg)
    if m:
        desc_idx = int(m.group(1))
    elif "Stringid" in desc_arg:
        desc_idx = 0
    else:
        nums = re.findall(r"\d+", desc_arg)
        if nums:
            desc_idx = int(nums[0])
    cl_arg = _extract_call(block, "SetCountLimit")
    mcl = re.match(r"\s*(\d+)\s*(?:,\s*(.+))?$", cl_arg.strip(), re.S)
    nums = re.findall(r"\d+", cl_arg)
    count_limit = int(mcl.group(1)) if mcl else (int(nums[0]) if nums else None)
    cl_group = None
    if mcl and mcl.group(2):
        cl_group = re.sub(r"\s+", "", mcl.group(2))
    mlbl = re.search(r"\b" + re.escape(var) + r":SetLabel\(\s*"
                     r"(0x[0-9a-fA-F]+|-?\d+)\s*\)", block)
    label = int(mlbl.group(1), 0) if mlbl else None
    role_texts = {}
    for role, setter in (("condition", "SetCondition"),
                         ("target", "SetTarget"),
                         ("operation", "SetOperation"),
                         ("cost", "SetCost"), ("value", "SetValue")):
        role_texts[role] = resolve_text(_extract_call(block, setter), funcs)
    return {
        "id": var, "types": sorted(set(types)), "codes": sorted(set(codes)),
        "ranges": sorted(set(ranges)), "properties": sorted(set(props)),
        "categories": sorted(set(cats)), "desc_idx": desc_idx,
        "count_limit": count_limit, "count_limit_group": cl_group,
        "label": label,
        "role_texts": role_texts, "raw_block": block[:2000],
    }


def _self_special(blocks, funcs):
    for var, block in blocks:
        if "EFFECT_SPSUMMON_PROC" not in block or "LOCATION_HAND" not in block:
            continue
        if "EFFECT_TYPE_FIELD" not in block:
            continue
        value_text = resolve_text(_extract_call(block, "SetValue"), funcs)
        m = re.search(r"return\s+0\s*,\s*(0x[0-9a-fA-F]+|\d+)", value_text)
        mask = int(m.group(1), 0) if m else None
        cl_arg = _extract_call(block, "SetCountLimit")
        nums = re.findall(r"\d+", cl_arg)
        return {"effect_id": var, "count_limit": int(nums[0]) if nums else None,
                "zone_mask": mask,
                "center_only": bool(mask is not None and (mask & 4)),
                "from": "hand"}
    return None


def raw_card_fact(cid, db, lua_text):
    funcs = extract_functions(lua_text or "")
    init_key = next((k for k in funcs if k.endswith("initial_effect")), None)
    if init_key is None and (lua_text or ""):
        init_key = "<top>"
        funcs[init_key] = lua_text
    init_text = funcs.get(init_key, "")
    blocks = _effect_blocks(init_text)
    parsed = [(var, block, _parse_block(var, block, funcs))
              for var, block in blocks]
    facts = []
    for var, block, pb in parsed:
        fact = build_effect_fact(pb, db, funcs, cid)
        locks = lock_from_effect_text(pb["role_texts"].get("operation", ""), funcs)
        if locks:
            fact["applies_locks"] = locks
        facts.append(fact)
    lock_info = extract_locks(lua_text or "", funcs, init_text)
    proc = parse_procedure(lua_text or "", funcs)
    self_special = _self_special(blocks, funcs)
    return {
        "id": int(cid), "db": db, "effects": facts,
        "self_special": self_special, "procedure": proc,
        "locks": lock_info, "raw_has_script": bool(lua_text),
        "missing_source": not bool(lua_text), "source": "raw_lua",
        "level_changes": [_level_fact(f) for f in facts
                          if f.get("level_change")],
        "center_required_effects": [
            f["id"] for f in facts if f.get("condition_requires_center")],
    }


def _level_fact(f):
    return {"effect_id": f["id"], **f["level_change"]}
