"""Extract structured effect facts from V2 effect JSON and raw Lua."""
import re

from .semantics_ast import ast_consts
from .semantics_effect_parts import (_cost_selection, _kind,
                                     _pick_prod_selection, _selection_facts,
                                     _source_locations)


def _attrs(effect):
    out = {}
    for a in effect.get("attrs", []):
        if a.get("node") == "AttrAction":
            out.setdefault(a.get("set"), []).append(a.get("args", []))
    return out


def _first_int(args):
    for x in ast_consts(args):
        if isinstance(x, int):
            return x
    return None


def _func_refs(args, funcs):
    names = []
    for x in ast_consts(args):
        if isinstance(x, str):
            if x.startswith("."):
                cand = "s" + x
                if cand in funcs:
                    names.append(cand)
            elif x in funcs:
                names.append(x)
    return names


def _text_for(attrs, key, funcs):
    names = []
    for args in attrs.get(key, ()):
        names.extend(_func_refs(args, funcs))
    return "\n".join(funcs.get(n, "") for n in names), names


def effect_fact(effect, funcs, raw_lua):
    attrs = _attrs(effect)
    consts = ast_consts(effect.get("attrs", []))
    types = sorted({c for c in consts if isinstance(c, str) and
                    c.startswith("EFFECT_TYPE")})
    codes = sorted({c for c in consts if isinstance(c, str) and
                    c.startswith(("EVENT_", "EFFECT_"))})
    ranges = sorted({c for c in consts if isinstance(c, str) and
                     c.startswith("LOCATION_")})
    kind = _kind(types)
    role_texts, role_names = {}, {}
    for role, key in (("condition", "SetCondition"), ("target", "SetTarget"),
                      ("operation", "SetOperation"), ("cost", "SetCost"),
                      ("value", "SetValue")):
        role_texts[role], role_names[role] = _text_for(attrs, key, funcs)
    desc_idx = None
    for args in attrs.get("SetDescription", ()):
        for n in ast_consts(args):
            if isinstance(n, int):
                desc_idx = n
    count_limit = None
    for args in attrs.get("SetCountLimit", ()):
        count_limit = _first_int(args)
    op = role_texts.get("operation", "")
    selection_calls = _selection_facts(op + "\n" + role_texts.get("target", ""),
                                       funcs)
    cost_calls = _selection_facts(role_texts.get("cost", ""), funcs)
    actions = []
    if "Duel.MoveToField" in op and "LOCATION_SZONE" in op:
        actions.append("place_zone")
    if "Duel.SynchroSummon" in op:
        actions.append("synchro_summon")
    if "Duel.SendtoHand" in op:
        actions.append("to_hand")
    if "Duel.SendtoDeck" in op and "LOCATION_EXTRA" in op:
        actions.append("to_extra")
    if "Duel.SpecialSummon" in op:
        actions.append("special_summon")
    cost_text = role_texts.get("cost", "")
    if "Duel.SendtoGrave" in cost_text and "REASON_COST" in cost_text:
        actions.append("cost_send_to_grave")
    positions = []
    if "POS_FACEUP_DEFENSE" in op:
        positions.append("faceup_defense")
    if "Duel.SelectYesNo" in op:
        positions.append("optional_yesno")
    self_return = bool("to_hand" in actions and
                       re.search(r"Duel\.SendtoHand\(\s*c\b", op))
    self_summon = ("special_summon" in actions and
                   re.search(r"SpecialSummon\(c\b", op) is not None)
    event = next((c for c in codes if c.startswith("EVENT_")), None)
    cond_center = (kind in ("ignition", "quick", "trigger_optional",
                            "trigger_forced", "activate") and
                   "GetSequence()==2" in role_texts.get("condition", "").replace(" ", ""))
    prod = _pick_prod_selection(actions, selection_calls)
    if self_return:
        prod = None
    cost_sel = _cost_selection(cost_calls)
    level_change = None
    if "EFFECT_UPDATE_LEVEL" in op and ("Duel.RegisterEffect" in op or
                                        ":RegisterEffect" in op):
        m = re.search(r"EFFECT_UPDATE_LEVEL[\s\S]{0,240}?SetValue\((-?\d+)\)", op)
        if m:
            target_filters = _selection_facts(
                role_texts.get("target", ""), funcs)
            seq = lvmin = None
            for c in target_filters:
                f = c.get("filter", {})
                if f.get("sequence_eq"):
                    seq = f["sequence_eq"][0]
                if f.get("level_min"):
                    lvmin = f["level_min"]
            level_change = {
                "delta": int(m.group(1)), "target_seq": seq,
                "target_level_min": lvmin,
                "optional_synchro": ("Duel.SelectYesNo" in op and
                                     "Duel.SynchroSummon" in op)}
    return {
        "id": effect.get("node_id"), "kind": kind,
        "types": types, "codes": codes, "ranges": ranges,
        "categories": sorted({c for c in consts if isinstance(c, str) and
                              c.startswith("CATEGORY_")}),
        "properties": sorted({c for c in consts if isinstance(c, str) and
                              c.startswith("EFFECT_FLAG_")}),
        "desc_idx": desc_idx, "count_limit": count_limit,
        "optional": bool(any("_O" in t for t in types) or
                         kind in ("quick", "trigger_optional")),
        "event": event, "actions": actions, "positions": positions,
        "self_return": self_return, "self_summon": self_summon,
        "condition_requires_center": cond_center,
        "source_locations": _source_locations(kind, ranges, role_texts, event),
        "selection": ({"call": prod["call"], "locations": prod["locations"],
                       "filter": prod["filter"]} if prod else None),
        "cost": ({"call": cost_sel["call"],
                  "locations": cost_sel["locations"],
                  "filter": cost_sel["filter"]} if cost_sel else None),
        "level_change": level_change,
        "funcs": {f"Set{k.capitalize()}": role_names.get(k, [])
                  for k in ("condition", "target", "operation", "cost", "value")},
    }
