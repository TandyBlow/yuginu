"""Shared effect-block analysis used by raw-Lua and V2 semantic sources."""
import re

from .effect_parse import (dotted_names, kind_of, overlay_cost, pick_cost,
                           pick_production, resolve_func, resolve_text,
                           selection_calls, source_locations)
from .filters import analyze_filter_text, filter_is_empty


def ast_field_refs(node, out=None):
    """Collect table.func references from a V2 AST fragment."""
    if out is None:
        out = []
    if isinstance(node, list):
        for x in node:
            ast_field_refs(x, out)
    elif isinstance(node, dict):
        if node.get("node") == "Field":
            obj = node.get("obj")
            if isinstance(obj, dict) and obj.get("node") == "Name" and obj.get("id"):
                out.append(f"{obj['id']}.{node.get('name')}")
        for v in node.values():
            if isinstance(v, (dict, list)):
                ast_field_refs(v, out)
    return out


def analyze_actions(types, codes, role_texts, kind, funcs=None):
    op = role_texts.get("operation", "")
    cost = role_texts.get("cost", "")
    cond = role_texts.get("condition", "")
    target = role_texts.get("target", "")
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
    if "Duel.SendtoGrave" in cost and "REASON_COST" in cost:
        actions.append("cost_send_to_grave")
    if "Duel.Remove" in cost:
        actions.append("cost_banish")
    if "Duel.Release" in cost:
        actions.append("cost_release")
    if "Duel.Detach" in op or "Duel.Detach" in cost:
        actions.append("detach")
    if "Duel.SendToGrave" in op or "SendtoGrave" in op:
        actions.append("send_to_grave")
    positions = []
    if "POS_FACEUP_DEFENSE" in op:
        positions.append("faceup_defense")
    if "POS_FACEDOWN_DEFENSE" in op:
        positions.append("facedown_defense")
    self_return = bool("to_hand" in actions and re.search(
        r"SendtoHand\(\s*(?:c|e:GetHandler\(\))", op))
    self_summon = bool("special_summon" in actions and re.search(
        r"SpecialSummon(?:Step)?\(\s*(?:c|e:GetHandler\(\))", op))
    self_to_extra = bool("to_extra" in actions and re.search(
        r"SendtoDeck\(\s*(?:c|e:GetHandler\(\))", op))
    event = next((c for c in codes if c.startswith("EVENT_")), None)
    cond_center = (kind in ("ignition", "quick", "trigger_optional",
                            "trigger_forced", "activate") and
                   re.search(r"GetSequence\(\)\s*==\s*2", cond) is not None)
    faceup = "POS_FACEDOWN" not in op and "Duel.SSet" not in op
    trig_exclude_self = bool(re.search(
        r"not\s+[\w.:]+:IsContains\(\s*(?:e:GetHandler\(\)|c)\s*\)", cond))
    trig_self_only = bool(re.search(
        r"(?<!not )[\w.:]+:IsContains\(\s*(?:e:GetHandler\(\)|c)\s*\)",
        cond)) and not trig_exclude_self
    trig_event_filter = None
    if kind.startswith("trigger") and event in (
            "EVENT_SUMMON_SUCCESS", "EVENT_SPSUMMON_SUCCESS",
            "EVENT_FLIP_SUMMON_SUCCESS", "EVENT_MSET", "EVENT_BE_MATERIAL"):
        ef = analyze_filter_text(cond)
        ef = {k: ef[k] for k in ("setcards", "type_masks", "race_bits",
                                 "attribute_bits", "code_eq", "not_codes",
                                 "attack_min", "attack_max")
              if ef.get(k) not in (None, 0, (), [])}
        if event == "EVENT_BE_MATERIAL":
            for tok, bit in (("REASON_LINK", 0x4000000),
                             ("REASON_SYNCHRO", 0x2000),
                             ("REASON_XYZ", 0x800000),
                             ("REASON_FUSION", 0x40)):
                if tok in cond:
                    tm = list(ef.get("type_masks") or ())
                    tm.append({"mask": bit, "all": False})
                    ef["type_masks"] = tm
        if ef:
            trig_event_filter = ef
    requires_emz_empty = bool(
        re.search(r"not\s+Duel\.IsExistingMatchingCard", cond) and
        re.search(r"GetSequence\(\)\s*>=\s*5", cond) and
        "LOCATION_MZONE" in cond)
    lp_gate = bool("PayLPCost" in cost or "CheckLPCost" in cost or
                   "GetLP()" in cond or "GetLP()" in op)
    level_change = None
    if "EFFECT_UPDATE_LEVEL" in op:
        m = re.search(r"SetValue\((-?\d+)\)", op)
        if m:
            tgt_calls = selection_calls(target, funcs or {})
            seq = lvmin = None
            for c in tgt_calls:
                f = c["filter"]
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
        "actions": actions, "positions": positions,
        "self_return": self_return, "self_summon": self_summon,
        "self_to_extra": self_to_extra,
        "condition_requires_center": bool(cond_center),
        "trigger_exclude_self": trig_exclude_self,
        "trigger_self_only": trig_self_only,
        "trigger_event_filter": trig_event_filter,
        "requires_emz_empty": requires_emz_empty, "lp_gate": lp_gate,
        "faceup": faceup, "level_change": level_change, "event": event,
    }


def build_effect_fact(block, db, funcs, cid):
    types = list(block.get("types") or ())
    codes = list(block.get("codes") or ())
    kind = kind_of(types)
    role = block.get("role_texts") or {}
    act = analyze_actions(types, codes, role, kind, funcs)
    op = role.get("operation", "")
    target = role.get("target", "")
    cost = role.get("cost", "")
    label = block.get("label")
    calls = selection_calls(op + "\n" + target, funcs, label)
    prod = pick_production(act["actions"], calls, act["self_summon"])
    cost_sel = pick_cost(selection_calls(cost, funcs, label))
    cost_detach = overlay_cost(cost, label)
    src_loc = source_locations(kind, block.get("ranges") or (),
                               role.get("condition", ""), act["event"])
    has_filter = bool(prod and not filter_is_empty(prod["filter"]))
    block_unknown = []
    if kind not in ("other", "continuous", "field") and not act["actions"] \
            and not act["level_change"]:
        block_unknown.append("no_action_recognized")
    if block.get("self_summon_proc"):
        block_unknown = []
    return {
        "id": block.get("id"), "kind": kind,
        "types": types, "codes": codes, "ranges": list(block.get("ranges") or ()),
        "categories": list(block.get("categories") or ()),
        "properties": list(block.get("properties") or ()),
        "desc_idx": block.get("desc_idx"), "count_limit": block.get("count_limit"),
        "count_limit_group": block.get("count_limit_group"),
        "optional": bool(any("_O" in t for t in types) or
                         kind in ("quick", "trigger_optional")),
        "event": act["event"], "actions": act["actions"],
        "positions": act["positions"], "self_return": act["self_return"],
        "self_summon": act["self_summon"],
        "self_to_extra": act["self_to_extra"],
        "condition_requires_center": act["condition_requires_center"],
        "trigger_exclude_self": act["trigger_exclude_self"],
        "trigger_self_only": act["trigger_self_only"],
        "trigger_event_filter": act["trigger_event_filter"],
        "requires_emz_empty": act["requires_emz_empty"],
        "lp_gate": act["lp_gate"],
        "cost_detach": cost_detach,
        "faceup": act["faceup"], "level_change": act["level_change"],
        "source_locations": src_loc,
        "selection": ({"call": prod["call"], "locations": prod["locations"],
                       "filter": prod["filter"]} if prod else None),
        "cost": ({"call": cost_sel["call"], "locations": cost_sel["locations"],
                  "filter": cost_sel["filter"]} if cost_sel else None),
        "coverage": {
            "condition": bool(role.get("condition", "").strip()),
            "cost": bool(cost.strip()),
            "target_text": bool(target.strip()),
            "operation": bool(op.strip()),
            "selection_filter": has_filter,
            "count_limit": block.get("count_limit") is not None,
            "source_locations": bool(src_loc),
            "actions": bool(act["actions"] or act["level_change"]),
        },
        "unknown": block_unknown,
    }
