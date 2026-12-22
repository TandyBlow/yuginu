"""V2-only semantic extraction from v2_script JSON and V2-emitted Lua."""
import json
import re

from .effect_common import (ast_field_refs, build_effect_fact, resolve_text)
from .locks import extract_locks, lock_from_effect_text
from .procedure import parse_procedure
from .v2_text import expr, functions_text


def _attr_groups(effect):
    out = {}
    for a in effect.get("attrs", ()):
        if a.get("node") == "AttrAction":
            out.setdefault(a.get("set"), []).append(a.get("args", []))
    return out


def _consts(node, out):
    if isinstance(node, list):
        for x in node:
            _consts(x, out)
    elif isinstance(node, dict):
        kind = node.get("node")
        if kind == "ConstRef":
            out.append(node.get("name"))
        elif kind == "Lit":
            out.append(node.get("value"))
        for k, v in node.items():
            if k not in ("node",) and isinstance(v, (dict, list)):
                _consts(v, out)
    return out


def _ints(node):
    return [x for x in _consts(node, []) if isinstance(x, int)
            and not isinstance(x, bool)]


def _strings(node):
    return [x for x in _consts(node, []) if isinstance(x, str)]


def _parse_v2_block(effect, funcs, base=None):
    attrs = _attr_groups(effect)
    all_consts = _consts(effect.get("attrs", []), [])
    types = sorted({c for c in all_consts if isinstance(c, str) and
                    c.startswith("EFFECT_TYPE")})
    codes = sorted({c for c in all_consts if isinstance(c, str) and
                    (c.startswith("EVENT_") or c.startswith("PHASE_") or c in (
                        "EFFECT_SPSUMMON_PROC", "EFFECT_UPDATE_LEVEL",
                        "EFFECT_NONTUNER", "EFFECT_CANNOT_SPECIAL_SUMMON",
                        "EFFECT_EXTRA_LINK_MATERIAL",
                        "EFFECT_SPSUMMON_CONDITION"))})
    ranges = sorted({c for c in all_consts if isinstance(c, str) and
                     c.startswith("LOCATION_")})
    props = sorted({c for c in all_consts if isinstance(c, str) and
                    c.startswith("EFFECT_FLAG_")})
    cats = sorted({c for c in all_consts if isinstance(c, str) and
                   c.startswith("CATEGORY_")})
    desc_idx = None
    for args in attrs.get("SetDescription", ()):
        ints = _ints(args)
        if ints:
            desc_idx = ints[-1]
        elif "Stringid" in json.dumps(args):
            desc_idx = 0
    label = None
    for args in attrs.get("SetLabel", ()):
        ints = _ints(args)
        if ints:
            label = int(ints[-1])
            break
    count_limit = None
    cl_group = None
    for args in attrs.get("SetCountLimit", ()):
        ints = _ints(args)
        if ints:
            count_limit = ints[0]
            if isinstance(args, list) and len(args) > 1:
                cl_group = re.sub(r"\s+", "", expr(args[1]))
            break
    role_texts = {}
    for role, key in (("condition", "SetCondition"), ("target", "SetTarget"),
                      ("operation", "SetOperation"), ("cost", "SetCost"),
                      ("value", "SetValue")):
        parts = []
        for args in attrs.get(key, ()):
            for name in ast_field_refs(args):
                t = resolve_text(name, funcs)
                if t:
                    parts.append(t)
            for c in _strings(args):
                if c in funcs:
                    parts.append(funcs[c])
        role_texts[role] = "\n".join(parts)
    block = {
        "id": effect.get("node_id"), "types": types, "codes": codes,
        "ranges": ranges, "properties": props, "categories": cats,
        "desc_idx": desc_idx, "count_limit": count_limit,
        "count_limit_group": cl_group, "label": label,
        "role_texts": role_texts,
    }
    if base:
        if not types:
            block["types"] = list(base.get("types", ()))
        if not ranges:
            block["ranges"] = list(base.get("ranges", ()))
        if not props:
            block["properties"] = list(base.get("properties", ()))
        if not cats:
            block["categories"] = list(base.get("categories", ()))
        base_events = [c for c in base.get("codes", ()) if c.startswith("EVENT_")]
        new_events = [c for c in codes if c.startswith("EVENT_")]
        if new_events:
            codes = [c for c in codes if not c.startswith("EVENT_")] + new_events
            codes = [c for c in base.get("codes", ()) if not c.startswith("EVENT_")] \
                + codes
            block["codes"] = sorted(set(codes))
        elif not codes:
            block["codes"] = list(base.get("codes", ()))
        else:
            block["codes"] = sorted(set(list(base.get("codes", ())) +
                                        [c for c in codes
                                         if not c.startswith("EVENT_")] +
                                        base_events))
        if desc_idx is None:
            block["desc_idx"] = base.get("desc_idx")
        if count_limit is None:
            block["count_limit"] = base.get("count_limit")
        if cl_group is None:
            block["count_limit_group"] = base.get("count_limit_group")
        if label is None:
            block["label"] = base.get("label")
        for role in role_texts:
            if not role_texts[role]:
                role_texts[role] = base.get("role_texts", {}).get(role, "")
    return block


def _self_special(blocks, facts):
    for b, f in zip(blocks, facts):
        if ("EFFECT_SPSUMMON_PROC" in b["codes"] and
                "LOCATION_HAND" in b["ranges"] and
                "EFFECT_TYPE_FIELD" in b["types"]):
            vt = b["role_texts"].get("value", "")
            m = re.search(r"return\s+0\s*,\s*(0x[0-9a-fA-F]+|\d+)", vt)
            mask = int(m.group(1), 0) if m else None
            return {"effect_id": b["id"], "count_limit": f.get("count_limit"),
                    "zone_mask": mask,
                    "center_only": bool(mask is not None and (mask & 4)),
                    "from": "hand"}
    return None


def v2_card_fact(cid, db, doc, funcs=None):
    funcs = funcs if funcs is not None else functions_text(doc)
    emitted = "\n".join(funcs.values())
    if not funcs:
        return {"id": int(cid), "db": db, "effects": [], "self_special": None,
                "procedure": {"method": None, "known": False,
                              "unknown": ["v2_no_functions"]},
                "locks": {"static": [], "unknown": [], "all": []},
                "raw_has_script": False, "missing_source": True,
                "missing_reason": "v2_no_functions", "source": "v2_only",
                "level_changes": [], "center_required_effects": [],
                "unknown": ["v2_no_functions"]}
    blocks, by_id = [], {}
    for e in doc.get("effects", ()):
        if "@" in str(e.get("node_id", "")):
            continue
        base = None
        if e.get("origin") == "clone" and isinstance(e.get("clone_of"), dict):
            base = by_id.get(e["clone_of"].get("id"))
        blk = _parse_v2_block(e, funcs, base=base)
        blocks.append(blk)
        by_id[blk["id"]] = blk
    facts = []
    for b in blocks:
        fact = build_effect_fact(b, db, funcs, cid)
        locks = lock_from_effect_text(b["role_texts"].get("operation", ""), funcs)
        if locks:
            fact["applies_locks"] = locks
        facts.append(fact)
    init_key = next((k for k in funcs if k.endswith("initial_effect")), None)
    init_text = funcs.get(init_key, emitted) if init_key else emitted
    lock_info = extract_locks(emitted, funcs, init_text)
    proc = parse_procedure(emitted, funcs)
    return {
        "id": int(cid), "db": db, "effects": facts,
        "self_special": _self_special(blocks, facts), "procedure": proc,
        "locks": lock_info, "raw_has_script": bool(emitted),
        "missing_source": False, "source": "v2_only",
        "level_changes": [{"effect_id": f["id"], **f["level_change"]}
                          for f in facts if f.get("level_change")],
        "center_required_effects": [
            f["id"] for f in facts if f.get("condition_requires_center")],
        "unknown": [],
    }
