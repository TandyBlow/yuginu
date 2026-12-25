"""Generic mapping rules from R23 semantics / R25.1 actions."""
import json
import re

from experiments.circular_v2.r253 import filters as FL

from .rule_tables import (ATTR_BITS, SUPPLY_OUTPUTS, INTERACTION_TYPES,
                          UTILITY_TYPES, CAP_OUTPUTS)
from .conditions import condition_tags, exogenous

_MARK = re.compile(r"[①-⑳]：")


def effect_clause(desc, desc_idx):
    """Slice text of the desc_idx-th circled clause; fallback to full desc."""
    d = desc or ""
    if desc_idx is None:
        return d
    try:
        idx = int(desc_idx)
    except Exception:
        return d
    marks = [m.start() for m in _MARK.finditer(d)]
    parts = [d[marks[i]:(marks[i + 1] if i + 1 < len(marks) else len(d))]
             for i in range(len(marks))]
    # clause that is only a built-in special summon method has no desc_idx
    if len(parts) >= 2 and "发动" not in parts[0] and "特殊召唤" in parts[0]:
        parts = parts[1:]
    if not (0 <= idx < len(parts)):
        return d
    return parts[idx]


def filter_match(cid, flt):
    if not flt:
        return True
    try:
        return FL.match_filters(int(cid), [flt])
    except Exception:
        return False


def filter_core(flt):
    f = flt or {}
    attr = tuple(sorted(attr_names(f)))
    race = tuple(sorted(str(g.get("bits") or g.get("mask") or "")
                        for g in f.get("race_groups") or ()))
    types = tuple(sorted(str(g.get("mask") or g.get("bits") or "")
                         for g in f.get("type_groups") or ()))
    return (attr, race, types,
            tuple(sorted(f.get("setcards") or ())),
            tuple(sorted(f.get("codes") or ())),
            f.get("level_min"), f.get("level_max"), f.get("level_eq"),
            f.get("rank_min"), f.get("rank_max"), f.get("rank_eq"),
            f.get("link_min"), f.get("link_max"), f.get("link_eq"),
            f.get("attack_min"), f.get("attack_max"),
            f.get("defense_min"), f.get("defense_max"))


def filter_sig(flt):
    return json.dumps(flt or {}, sort_keys=True, ensure_ascii=False,
                      default=str)


def filter_is_specific(flt):
    if not flt:
        return False
    keys = ("attr_groups", "race_groups", "type_groups", "setcards",
            "codes", "level_min", "level_max", "level_eq", "rank_min",
            "rank_max", "rank_eq", "link_min", "link_max", "link_eq",
            "attack_min", "attack_max", "defense_min", "defense_max")
    for k in keys:
        v = flt.get(k)
        if k in ("attr_groups", "race_groups", "type_groups"):
            if any(g.get("bits") or g.get("mask") for g in v or ()):
                return True
        elif v not in (None, [], ()):
            return True
    return False


def attr_names(flt):
    out = []
    for g in (flt or {}).get("attr_groups") or ():
        out.extend(g.get("names") or ())
    return sorted(set(out))


def cost_filters(action):
    out = []
    for c in action.get("C") or ():
        if c.get("k") != "cost" or c.get("self"):
            continue
        flt = c.get("filter") or {}
        if not filter_is_specific(flt):
            continue
        out.append({"zones": [str(z).lower() for z in c.get("zones") or ()],
                    "filter": flt, "min": int(c.get("min") or 1),
                    "cost": c.get("cost") or "",
                    "eid": action.get("effect") or ""})
    return out


def action_requirements(action):
    """Target requirements in R exists clauses (e.g. deck target for summon)."""
    out = []
    for r in action.get("R") or ():
        if r.get("k") != "exists" or r.get("owner") != "self":
            continue
        flt = r.get("filter") or {}
        if not filter_is_specific(flt):
            continue
        zones = [str(z).lower() for z in r.get("zones") or ()]
        out.append({"zones": zones, "filter": flt, "min": int(r.get("min") or 1),
                    "role": r.get("role") or "", "eid": action.get("effect") or ""})
    return out


def action_caps(action):
    out = []
    for e in action.get("E") or ():
        if e.get("k") == "cap" and e.get("cap"):
            out.append({"cap": e["cap"], "eid": action.get("effect") or "",
                        "subtypes": list(e.get("subtypes") or ()),
                        "target_scope": e.get("target_scope") or "",
                        "state": e.get("state") or ""})
        elif e.get("k") == "resource" and e.get("subtype"):
            out.append({"cap": "resource:" + str(e["subtype"]),
                        "eid": action.get("effect") or "",
                        "subtypes": [e.get("subtype")], "target_scope": "",
                        "state": ""})
    return out


def cap_output(cap):
    if cap in CAP_OUTPUTS:
        return CAP_OUTPUTS[cap]
    if cap.startswith("resource:"):
        sub = cap.split(":", 1)[1]
        if sub in ("summon_deck", "revive_gy", "hand_self_summon"):
            return "special_summon"
        if sub in ("search_deck", "extra_xyz_summon"):
            return "search" if sub == "search_deck" else "extra_summon"
        if sub == "send_deck_or_extra_to_grave":
            return "grave_setup"
    return "utility"


def supply_outputs(kind, zones=(), s_type="", owner="self", random=False):
    if kind == "interaction":
        return [INTERACTION_TYPES.get(s_type, "utility")]
    if kind == "utility":
        return [UTILITY_TYPES.get(s_type, "utility")]
    if kind in ("to_hand", "to_deck"):
        if owner in ("any", "opp") and any(z in ("mzone", "szone", "field")
                                            for z in zones):
            return ["removal"]
        return ["recycle"]
    if kind == "place_field" or kind == "set":
        return ["set_quick" if "szone" in zones else "utility"]
    if kind == "self_summon":
        return ["extender", "field_body", "special_summon"]
    out = list(SUPPLY_OUTPUTS.get(kind, []))
    if kind == "summon":
        if "deck" in zones:
            out.append("deck_summon")
        if "extra" in zones:
            out.append("extra_summon")
    return out or ["utility"]
