"""Normalized action ops and prompt matching for R22 tactics."""
import re

from . import card_meta as CM

from .op_parse import (CARD_LOC, LOC_NAME, parse_label, op_from_choice, is_pass_op, _choice_codes, _op_codes, _role_matches, _pred_match)

def op_matches(op, prompt, choice):
    """Return (ok, specificity) if choice satisfies op at prompt."""
    pname = (prompt or {}).get("name")
    if op.get("prompt") and pname and op["prompt"] != pname:
        return False, 0
    t = op.get("type")
    lab = str(choice.get("label", ""))
    ct = parse_label(lab, prompt)
    if t == "chain":
        if ct["type"] != "chain":
            return False, 0
        if op.get("code") and ct.get("code") != op["code"]:
            return False, 0
        if op.get("desc") is not None and ct.get("desc") is not None and \
                op["desc"] != ct["desc"]:
            return False, 0
        return True, 3
    if t in ("activate", "summon", "mset", "sset", "spsummon", "reposition"):
        if ct["type"] != t:
            return False, 0
        if op.get("code") and ct.get("code") != op["code"]:
            return False, 0
        if t == "activate" and op.get("desc") is not None and \
                ct.get("desc") is not None and op["desc"] != ct["desc"]:
            return False, 0
        return True, 3
    if t in ("select", "unselect_pick", "select_sum"):
        if pname and pname not in (
                "SELECT_CARD", "SELECT_TRIBUTE", "SELECT_RELEASE",
                "SELECT_SUM", "SELECT_UNSELECT_CARD", "SELECT_UNSELECT",
                "SELECT_DISFIELD", "SELECT_SPSUMMON_CARD", "SELECT_FUSION",
                "SELECT_SYNCHRO", "SELECT_XYZ", "SELECT_LINK",
                "SELECT_MATERIAL"):
            return False, 0
        if op.get("role"):
            if not _pred_match(op, choice):
                return False, 0
            mrule = (op.get("role") or {}).get("material_rule") or {}
            if mrule.get("kind") == "link":
                cc = _choice_codes(choice)
                if cc and not CM.type_flags(cc[0]).get("link"):
                    return True, 4
                return True, 1
            cc = _choice_codes(choice)
            oc = _op_codes(op)
            if oc and sorted(oc) == cc:
                return True, 3
            return True, 2
        oc, cc = _op_codes(op), _choice_codes(choice)
        if oc:
            if sorted(oc) != cc:
                return False, 0
            return True, 3
        if op.get("count") and len(cc) != op["count"]:
            return False, 0
        return True, 2
    if t in ("place", "select_place"):
        if not lab.startswith("place:"):
            return False, 0
        if op.get("player") is not None and ct.get("player") != op["player"]:
            return False, 0
        if op.get("loc") is not None and ct.get("loc") != op["loc"]:
            return False, 0
        spec = 3 if ct.get("seq") == op.get("seq") else 2
        return True, spec
    if t in ("position", "select_position"):
        if not lab.startswith("position:"):
            return False, 0
        if op.get("value") is not None and ct.get("value") != op["value"]:
            return False, 0
        return True, 3
    if t in ("yes", "no", "option", "effectyn"):
        if op.get("code") is not None and ct.get("code") is not None and \
                op.get("code") != ct.get("code"):
            return False, 0
        if t in ("effectyn", "option"):
            if not lab.startswith(t):
                return False, 0
            if op.get("value") is not None:
                tail = lab.split(":", 1)[1] if ":" in lab else ""
                if tail and tail.split(":")[0] != str(op["value"]):
                    return False, 0
            return True, 3
        if t == "yes":
            if not lab.startswith("yes"):
                return False, 0
            return True, 3
        if not lab.startswith("no") and not lab.startswith("cancel"):
            return False, 0
        return True, 3
    if t == "attack":
        if not lab.startswith("attack:"):
            return False, 0
        if op.get("code") and ct.get("code") != op["code"]:
            return False, 0
        return True, 3
    if t == "direct_attack":
        return lab == "direct_attack", 3
    if t in ("to_bp", "to_ep", "to_m2", "finish", "cancel", "no_chain"):
        return lab == t, 3
    return (lab == op.get("label")), 1


def eng_prefix(lab, t):
    if t == "yes" and lab.startswith("yes"):
        return "yes"
    if t == "no" and (lab.startswith("no") or lab.startswith("cancel")):
        return "no"
    return lab.split(":", 1)[0]


def best_match(ops, prompt, legal):
    """Find best (op_index, choice_index, spec) among pending ops/choices."""
    best = None
    for oi, op in enumerate(ops):
        for ci, ch in enumerate(legal):
            ok, spec = op_matches(op, prompt, ch)
            if not ok:
                continue
            # prefer earlier pending ops, then specificity
            score = (spec, -oi)
            if best is None or score > best[0]:
                best = (score, oi, ci)
    return best
