"""Pendulum executor label matching and placement helpers."""
from ..r8 import guide as g8
from .pendulum_ops import NEW_OPS

BASE = {}


def wanted_sequence_r11(step):
    op = step.get("op")
    if op == "pendulum_summon":
        return [int(x) for x in step.get("targets") or ()]
    if op == "place_pzone":
        return [int(step.get("actor", 0) or 0)]
    if op in ("pzone_destroy", "pzone_destroy_draw"):
        return []
    if op == "proc_summon":
        return [int(step.get("target", 0) or 0)] + [
            int(x) for x in step.get("materials") or ()]
    return BASE["wanted_seq"](step)

def wanted_r11(step):
    if step.get("op") in NEW_OPS:
        return wanted_sequence_r11(step)
    return BASE["wanted"](step)

def primary_match_r11(label, step, facts):
    try:
        if BASE["primary_match"](label, step, facts):
            return True
    except Exception:
        pass
    op = step.get("op")
    info = g8.parse_label(label)
    actor = int(step.get("actor", step.get("target", 0)) or 0)
    if op == "place_pzone":
        return label.startswith("activate") and info["code"] == actor
    if op == "pendulum_summon":
        if not label.startswith("spsummon:"):
            return False
        parts = label.split(":")
        try:
            loc = int(parts[2])
        except (IndexError, ValueError):
            loc = None
        return loc == 8
    if op in ("pzone_destroy", "pzone_destroy_draw", "proc_summon"):
        if label.startswith(("activate", "spsummon", "summon", "chain")):
            if info["code"] != actor:
                return False
            d = g8.desc_of(step, facts)
            if d is None or info["desc_idx"] is None:
                return True
            return int(info["desc_idx"]) == int(d)
        return False
    return False

def choose_place_r11(legal, step):
    if step and step.get("op") == "place_pzone":
        slot = int(step.get("slot") or 0)
        for c in legal:
            pl = g8.parse_label(c["label"]).get("place")
            if pl and pl[1] == 8 and pl[2] == slot:
                return c, None
        return BASE["choose_place"](legal, step)
    if step and step.get("op") == "pendulum_summon":
        cells = []
        for c in legal:
            pl = g8.parse_label(c["label"]).get("place")
            if pl and pl[1] == 4:
                cells.append((pl[2], c))
        if cells:
            return min(cells, key=lambda x: x[0])[1], None
    return BASE["choose_place"](legal, step)

def match_chain_r11(legal, plan, cursor, facts):
    idx, st, choice = BASE["match_chain"](legal, plan, cursor, facts)
    if choice is not None and choice.get("label") != "no_chain":
        return idx, st, choice
    best = None
    for c in legal:
        lab = c.get("label", "")
        if not lab.startswith("chain:"):
            continue
        info = g8.parse_label(lab)
        for i in range(cursor, min(len(plan), cursor + 12)):
            s2 = plan[i]
            if s2.get("op") not in NEW_OPS and not s2.get("from_pzone") and \
                    not s2.get("pendulum_self_destroy"):
                continue
            if int(s2.get("actor", 0) or 0) != int(info["code"] or -1):
                continue
            d = g8.desc_of(s2, facts)
            if info["desc_idx"] is not None and d is not None and \
                    int(info["desc_idx"]) != int(d):
                continue
            key = (i, lab)
            if best is None or key < best[0]:
                best = (key, i, s2, c)
            break
    if best is not None:
        return best[1], best[2], best[3]
    return idx, st, choice
