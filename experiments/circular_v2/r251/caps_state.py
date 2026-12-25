"""State-level capability profile computed from compiled actions."""
from . import actions as AC
from . import bindings as B
from . import cards as C
from . import state as ST

IMPEDANCE = {"negate", "removal", "erase", "grave_banish", "negate_relation"}
TERMINAL = IMPEDANCE | {"discard", "lock", "protection", "recovery",
                        "direct_win", "burn"}
CAP_KINDS_EXTRA = {"lock_special_summon"}


def _source_zone_for(s, cid, action):
    kind = action["kind"]
    zones = [z for p in action.get("P") or () if p.get("k") == "self_zone"
             for z in p.get("zones") or ()]
    if kind == "hand_self_summon":
        zones = ["HAND"]
    for z in zones:
        if ST.in_zone(s, cid, z):
            if z == "SZONE":
                ent = next((x for x in s["szone"] if x["cid"] == cid), None)
                p = next((p for p in action.get("P") or ()
                          if p.get("k") == "trap_ready"), None)
                if p and p.get("needs_prior_turn", True) and ent and \
                        int(ent.get("set_turn") or 0) >= s["turn"]:
                    continue
            return z
    return None


def _trigger_ok(s, action):
    if not action["kind"].startswith("trigger"):
        return True
    for t in action.get("T") or ():
        if t.get("k") != "trigger_event":
            continue
        ev = t.get("event")
        actor = t.get("actor")
        if actor == "opponent":
            if not ST.has_event(s, ev, None, side="opp"):
                return False
        elif actor in ("any", None):
            if not (ST.has_event(s, ev, None, side="self") or
                    ST.has_event(s, ev, None, side="opp")):
                return False
        else:
            if not ST.has_event(s, ev, action["card"], side="self"):
                return False
    return True


def _source_cards(s):
    seen = []
    for z in ("MZONE", "SZONE", "GRAVE", "HAND", "REMOVED", "EXTRA"):
        for c in ST.zones_of(s, z, "self"):
            if c not in seen:
                seen.append(c)
    return seen


def caps_for_state(s, optimistic=False, actions_fn=AC.card_actions):
    units = []
    seen = set()
    for cid in _source_cards(s):
        for a in actions_fn(cid):
            if not _source_zone_for(s, cid, a):
                continue
            if not optimistic and not _trigger_ok(s, a):
                continue
            bs, info = B.enumerate_bindings(s, a, optimistic=optimistic, limit=2)
            if not bs:
                continue
            for e in a.get("E") or ():
                if e.get("k") != "cap":
                    continue
                key = (cid, a.get("effect"), e.get("cap"), e.get("mode"),
                       e.get("scope"), e.get("hardness"), e.get("subtype"))
                if key in seen:
                    continue
                seen.add(key)
                units.append({
                    "card": cid, "effect": a.get("effect"),
                    "action": a.get("id"), "cap": e.get("cap"),
                    "mode": e.get("mode"), "scope": e.get("scope"),
                    "hardness": e.get("hardness"),
                    "subtype": e.get("subtype"),
                    "targets": e.get("subtypes") or [],
                    "state": e.get("state"), "uses": e.get("uses"),
                })
    return units


def profile(units):
    out = {"impedance": 0, "negate": 0, "removal": 0, "erase": 0,
           "grave_banish": 0, "discard": 0, "lock": 0, "protection": 0,
           "recovery": 0, "direct_win": 0, "burn": 0,
           "activation_negate": 0, "effect_negate": 0, "omni_negate": 0,
           "hard_negate": 0, "soft_negate": 0, "field_wipe": 0}
    for u in units:
        c = u["cap"]
        if c in TERMINAL:
            out[c] = out.get(c, 0) + 1
        if c in IMPEDANCE:
            out["impedance"] += 1
        if c == "negate":
            if u["mode"] == "activate":
                out["activation_negate"] += 1
            if u["mode"] == "effect":
                out["effect_negate"] += 1
            if u["scope"] == "omni":
                out["omni_negate"] += 1
            if u["hardness"] == "hard":
                out["hard_negate"] += 1
            if u["hardness"] == "soft":
                out["soft_negate"] += 1
        if c == "removal" and "destroy_all" in (u["targets"] or []):
            out["field_wipe"] += 1
    return out


def state_profile(s, optimistic=False):
    return profile(caps_for_state(s, optimistic=optimistic))


def meets(prof, goal):
    """goal: dict field -> minimum count."""
    for k, v in (goal or {}).items():
        if int(prof.get(k, 0)) < int(v):
            return False
    return True


def pareto_vectors(vectors, keys):
    out = []
    for v in vectors:
        dominated = False
        for w in vectors:
            if w is v:
                continue
            if all(w.get(k, 0) >= v.get(k, 0) for k in keys) and \
                    any(w.get(k, 0) > v.get(k, 0) for k in keys):
                dominated = True
                break
        if not dominated:
            out.append(v)
    return out
