"""Generic capability predicates G over states and traces.

These are research capabilities, not named real-deck end boards.
"""
from experiments.circular_v2.r23 import actions as AC
from experiments.circular_v2.r231 import capability as CAP, patches
from experiments.circular_v2.r231.patch_locks import _normal_slots

INTERACTION_KINDS = {"interaction", "destroy", "banish", "steal",
                     "to_deck", "discard_effect"}

PREDICATES = (
    "started", "field_value", "two_same_level", "extra_summon_possible",
    "terminal_interaction", "normal_slot_and_field", "has_usable_hand",
    "extra_normal_available", "continues_after_cost", "continues_after_negate",
    "retained_interaction_ge2", "grind_resource",
)


def _field_monsters(state):
    return [x for x in (state.mzone + state.emz)
            if x.get("token") is not True and int(x.get("cid") or 0) > 0]


def _acts(state):
    return AC.enumerate_actions(state) if not state.pending else []


def started(state):
    return bool(_field_monsters(state)) or bool(
        state.flags.get("extra_summoned")) or bool(
        CAP.capability(state)["terminal"])


def field_value(state):
    return bool(CAP.capability(state)["field_power"])


def two_same_level(state):
    lv = []
    for x in _field_monsters(state):
        fl = x["ident"]["flags"]
        if fl.get("monster") and not (fl.get("xyz") or fl.get("link")):
            v = x["ident"].get("level") or 0
            if v > 0:
                lv.append(v)
    return len(lv) != len(set(lv)) if lv else False


def extra_summon_possible(state):
    return any(a.get("type") == "extra_summon" for a in _acts(state))


def hand_terminal_potential(state):
    """Any card in hand whose semantics can produce terminal interaction."""
    for inst in state.hand:
        cid = inst.get("cid", 0)
        if cid <= 0:
            continue
        try:
            cs = patches._semantics(cid)
        except Exception:
            continue
        for e in cs.get("effects") or ():
            kinds = {s.get("kind") for s in (e.get("supplies") or ())}
            if kinds & (INTERACTION_KINDS | {"interaction"}):
                return True
    return False


def terminal_interaction(state):
    cap = CAP.capability(state)
    if cap["terminal"]:
        return True
    return hand_interaction_count(state) > 0 or hand_terminal_potential(state)


def normal_slot_and_field(state):
    return _normal_slots(state) > 0 and bool(_field_monsters(state))


def has_usable_hand(state):
    uids = {x["uid"] for x in state.hand}
    if not uids:
        return False
    return any(a.get("inst_uid") in uids for a in _acts(state))


def extra_normal_available(state):
    return _normal_slots(state) > 0


def hand_interaction_count(state):
    n = 0
    for inst in state.hand:
        if inst.get("cid", 0) <= 0:
            continue
        try:
            cs = patches._semantics(inst["cid"])
        except Exception:
            continue
        hit = False
        for e in cs.get("effects") or ():
            zs = e.get("zones") or []
            kinds = {s.get("kind") for s in (e.get("supplies") or ())}
            if "hand" in zs and (kinds & INTERACTION_KINDS):
                hit = True
                break
            if e.get("trigger_like") and (kinds & INTERACTION_KINDS):
                hit = True
                break
        if hit:
            n += 1
    return n


def retained_interaction_ge2(state):
    return hand_interaction_count(state) >= 2


def grind_resource(state):
    cap = CAP.capability(state)
    return len(cap["terminal"]) > 0 or len(cap["actions"]) > 0


def eval_predicate(name, state):
    fn = {"started": started, "field_value": field_value,
          "two_same_level": two_same_level,
          "extra_summon_possible": extra_summon_possible,
          "terminal_interaction": terminal_interaction,
          "normal_slot_and_field": normal_slot_and_field,
          "has_usable_hand": has_usable_hand,
          "extra_normal_available": extra_normal_available,
          "retained_interaction_ge2": retained_interaction_ge2,
          "grind_resource": grind_resource}.get(name)
    return bool(fn(state)) if fn else False


def eval_trace_predicate(name, rec):
    """Predicates that depend on the path's paid costs."""
    if name == "continues_after_cost":
        steps = rec.get("trace") or []
        if not rec["capability"]["effective"] and not rec["capability"][
                "actions"]:
            return False
        paid = False
        for i, st in enumerate(steps):
            d = st.get("diff") or {}
            kinds = {m["from"] + "->" + m["to"] for m in d.get("moved") or ()}
            if d.get("normal_used_delta") or "hand->grave" in kinds or \
                    "mzone->grave" in kinds or any(
                        m.get("prov") in ("discarded", "tribute", "sent")
                        for m in d.get("moved") or ()) or \
                    "cost" in (d.get("flags") or {}):
                paid = True
            if paid and i < len(steps) - 1:
                return True
            if paid and rec["capability"]["effective"]:
                return True
        return False
    if name == "continues_after_negate":
        # Approximate: capability exists without relying on first action's card
        steps = rec.get("trace") or []
        if len(steps) < 2:
            return False
        return bool(rec["capability"]["effective"])
    return eval_predicate(name, rec.get("state"))
