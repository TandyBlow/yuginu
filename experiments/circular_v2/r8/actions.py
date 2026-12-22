"""Abstract operator generation for hand actions and all card effects."""
from .actions_extra import extra_summon_ops
from .actions_effects import effect_ops
from .core import decode_level
from .state import (add_grave, clone, events_after, place_field, place_szone,
                    state_key, is_monster_db, is_spell_db, is_trap_db)


def _self_special_ops(state, facts, code, forbidden):
    if code in forbidden or state["hand"][code] <= 0:
        return
    fact = facts.get(code) or {}
    ss = fact.get("self_special")
    if not ss:
        return
    if (code, "self_special") in state["used"]:
        return
    ns = clone(state)
    ns["hand"][code] -= 1
    if ns["hand"][code] == 0:
        del ns["hand"][code]
    seq = place_field(ns, code, decode_level(fact.get("db")),
                      need_center=bool(ss.get("center_only")),
                      avoid_center=not ss.get("center_only"))
    if seq is None:
        return
    ns["used"] = ns["used"] | {(code, "self_special")}
    yield ns, {"op": "self_special", "actor": code, "target": code,
               "zone": seq, "center_only": bool(ss.get("center_only"))}


def _tribute_pick(state, count):
    entries = sorted(state["field"].items(), key=lambda kv: (kv[0] == 2, kv[0]))
    if len(entries) < count:
        return None
    return [seq for seq, _v in entries[:count]]


def _normal_ops(state, facts, code, forbidden):
    if code in forbidden or state["normal_used"] or state["hand"][code] <= 0:
        return
    fact = facts.get(code) or {}
    db = fact.get("db")
    if not is_monster_db(db):
        return
    if not fact.get("effects") and not fact.get("self_special") and \
            not fact.get("procedure"):
        return
    level = decode_level(db)
    need = 2 if level >= 7 else (1 if level >= 5 else 0)
    trib = []
    if need:
        pick = _tribute_pick(state, need)
        if pick is None:
            return
        trib = pick
    ns = clone(state)
    ns["hand"][code] -= 1
    if ns["hand"][code] == 0:
        del ns["hand"][code]
    tribute_codes = []
    for seq in trib:
        mat = ns["field"].pop(seq)
        add_grave(ns, mat["code"])
        tribute_codes.append(mat["code"])
    seq = place_field(ns, code, level,
                      need_center=bool(fact.get("center_required_effects")),
                      avoid_center=True, normal_summoned=True)
    if seq is None:
        return
    ns["normal_used"] = True
    yield ns, {"op": "normal_summon", "actor": code, "target": code,
               "zone": seq, "tributes": sorted(trib),
               "tribute_codes": sorted(tribute_codes)}


def _szone_ops(state, facts, code, forbidden):
    if code in forbidden or state["hand"][code] <= 0:
        return
    fact = facts.get(code) or {}
    db = fact.get("db")
    if is_spell_db(db):
        ns = clone(state)
        zs = place_szone(ns, code, faceup=True)
        if zs is None:
            return
        ns["hand"][code] -= 1
        if ns["hand"][code] == 0:
            del ns["hand"][code]
        yield ns, {"op": "activate_szone", "actor": code, "target": code,
                   "szone_seq": zs, "faceup": True}
    elif is_trap_db(db):
        ns = clone(state)
        zs = place_szone(ns, code, faceup=False)
        if zs is None:
            return
        ns["hand"][code] -= 1
        if ns["hand"][code] == 0:
            del ns["hand"][code]
        yield ns, {"op": "set_szone", "actor": code, "target": code,
                   "szone_seq": zs, "faceup": False}


def generate_ops(state, facts, constraints=None, forbidden=frozenset()):
    seen = set()

    def emit(ns, step):
        if constraints is not None and not constraints.allows(step):
            return None
        ns["events"] = events_after(facts, state, step)
        key = (state_key(ns), step.get("op"), step.get("actor"),
               step.get("target"), step.get("effect_id"),
               tuple(step.get("materials") or ()))
        if key in seen:
            return None
        seen.add(key)
        return ns, step

    for code in sorted(c for c, n in state["hand"].items() if n > 0):
        for gen in (_self_special_ops(state, facts, code, forbidden),
                    _normal_ops(state, facts, code, forbidden),
                    _szone_ops(state, facts, code, forbidden)):
            for ns, step in gen:
                item = emit(ns, step)
                if item:
                    yield item

    def scan_location(loc):
        if loc in ("hand", "grave", "removed"):
            return sorted(c for c, n in state[loc].items() if n > 0)
        if loc == "field":
            return sorted({v["code"] for v in state["field"].values()})
        if loc == "szone":
            return sorted({v["code"] for v in state["szone"].values()})
        return []

    done = set()
    for loc in ("field", "szone", "hand", "grave", "removed"):
        for code in scan_location(loc):
            if (loc, code) in done:
                continue
            done.add((loc, code))
            fact = facts.get(code) or {}
            for e in fact.get("effects", ()):
                for ns, step in effect_ops(state, facts, code, e, forbidden):
                    item = emit(ns, step)
                    if item:
                        yield item
    for ns, step in extra_summon_ops(state, facts):
        item = emit(ns, step)
        if item:
            yield item
