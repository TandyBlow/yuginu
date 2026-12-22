"""Label parsing and plan-step matching helpers for R8 guides."""
import re

EFFECT_OPS = ("search", "recover", "place_zone", "level_change",
              "special_summon", "self_summon", "send_to_grave")
TRIGGER_KINDS = ("trigger_optional", "trigger_forced", "trigger")


def parse_label(label):
    parts = label.split(":")
    pref = parts[0]
    out = {"prefix": pref, "code": None, "desc_idx": None, "place": None}
    if pref in ("activate", "spsummon", "summon", "chain", "attack", "select",
                "sset", "select_sum"):
        for p in parts[1:]:
            if p.startswith("c") and p[1:].isdigit():
                out["code"] = int(p[1:])
                break
    if pref in ("activate", "chain") and out["code"]:
        for p in parts[1:]:
            if p.startswith("d") and p[1:].isdigit():
                out["desc_idx"] = int(p[1:]) - out["code"] * 16
                break
    if pref == "yes" and len(parts) > 1 and parts[1].startswith("c"):
        out["code"] = int(parts[1][1:])
    if pref == "place" and len(parts) > 1:
        vals = parts[1].split(",")[0].split("/")
        if len(vals) == 3:
            out["place"] = tuple(int(x) for x in vals)
    return out


def label_codes(label):
    return [int(x) for x in re.findall(r"c(\d+)", label)]


def choice_codes(choice):
    out = [int(r["code"]) for r in choice.get("cards", ()) if "code" in r]
    if not out:
        out = label_codes(choice.get("label", ""))
    return out


def effect_for(step, facts):
    fact = (facts or {}).get(int(step.get("actor", 0) or 0)) or {}
    for e in fact.get("effects", ()):
        if e.get("id") == step.get("effect_id"):
            return e
    return None


def kind_of(step, facts):
    return (effect_for(step, facts) or {}).get("kind", "")


def desc_of(step, facts):
    e = effect_for(step, facts)
    if e is not None and e.get("desc_idx") is not None:
        return e.get("desc_idx")
    return step.get("desc_idx")


def is_effect_step(step, facts):
    if step.get("op") not in EFFECT_OPS:
        return False
    if step.get("effect_id") is None:
        return False
    return True


def chain_match(label, step, facts):
    if not label.startswith("chain:") or not is_effect_step(step, facts):
        return False
    if kind_of(step, facts) not in ("quick", "trigger_optional",
                                     "trigger_forced"):
        return False
    info = parse_label(label)
    if info["code"] != int(step.get("actor", -1)):
        return False
    d = desc_of(step, facts)
    if info["desc_idx"] is not None and d is not None:
        return int(info["desc_idx"]) == int(d)
    return True


def primary_match(label, step, facts):
    info = parse_label(label)
    op = step.get("op")
    code = int(step.get("actor", step.get("target", 0)) or 0)
    target = int(step.get("target", 0) or 0)
    if label.startswith("chain:"):
        return chain_match(label, step, facts)
    if op in ("self_special", "synchro", "xyz", "link"):
        return info["prefix"] == "spsummon" and info["code"] == target
    if op == "normal_summon":
        return info["prefix"] == "summon" and info["code"] == target
    if op == "activate_szone":
        return info["prefix"] == "activate" and info["code"] == code
    if op == "set_szone":
        return info["prefix"] in ("sset", "mset") and \
            info["code"] == (target or code)
    if op == "recover":
        if info["prefix"] == "yes":
            return info["code"] == code
    if op == "level_change":
        if info["prefix"] == "activate" and info["code"] == code:
            d = desc_of(step, facts)
            return d is None or info["desc_idx"] is None or info["desc_idx"] == d
    if op in EFFECT_OPS:
        kind = kind_of(step, facts)
        d = desc_of(step, facts)
        if info["prefix"] == "yes":
            return info["code"] == code and (
                kind in TRIGGER_KINDS or op == "recover" or kind == "")
        if info["prefix"] == "activate":
            if info["code"] != code:
                return False
            if d is None or info["desc_idx"] is None:
                return True
            return int(info["desc_idx"]) == int(d)
    return False


def wanted(step):
    op = step.get("op")
    if op in ("synchro", "xyz", "link"):
        return [int(x) for x in step.get("materials") or ()]
    if op == "normal_summon":
        return [int(x) for x in step.get("tribute_codes") or ()]
    if op == "special_summon" and step.get("cost"):
        return [int(step["cost"]), int(step["target"])]
    if step.get("target"):
        return [int(step["target"])]
    return []
