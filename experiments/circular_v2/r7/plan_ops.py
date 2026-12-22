"""Abstract-state operators derived generically from semantic card facts."""
from .plan_effects import _effect_ops
from .plan_state import (_add_grave, _center_required, _level, _place_field,
                         _type, clone, init_state, state_key)


def _self_special_ops(state, facts, code):
    fact = facts.get(code) or {}
    ss = fact.get("self_special")
    if not ss or state["hand"][code] <= 0:
        return
    if (code, "self_special") in state["used"]:
        return
    ns = clone(state)
    ns["hand"][code] -= 1
    if ns["hand"][code] == 0:
        del ns["hand"][code]
    seq = _place_field(ns, code, _level(facts, code),
                       need_center=bool(ss.get("center_only")),
                       avoid_center=not ss.get("center_only"))
    if seq is None:
        return
    ns["used"] = ns["used"] | {(code, "self_special")}
    yield ns, {"op": "self_special", "actor": code, "target": code,
               "zone": seq, "center_only": bool(ss.get("center_only"))}


def _normal_ops(state, facts, code):
    if state["normal_used"] or state["hand"][code] <= 0:
        return
    fact = facts.get(code) or {}
    if not fact.get("effects") and not fact.get("self_special") and \
            not fact.get("procedure"):
        return
    ns = clone(state)
    ns["hand"][code] -= 1
    if ns["hand"][code] == 0:
        del ns["hand"][code]
    seq = _place_field(ns, code, _level(facts, code),
                       need_center=_center_required(fact), avoid_center=True)
    if seq is None:
        return
    ns["normal_used"] = True
    yield ns, {"op": "normal_summon", "actor": code, "target": code,
               "zone": seq}


def _synchro_ops(state, facts):
    tuners = [(seq, v) for seq, v in sorted(state["field"].items())
              if _type(facts, v["code"]) & 4096]
    if not tuners:
        return
    for extra_code in sorted(c for c, n in state["extra"].items() if n > 0):
        fact = facts.get(extra_code) or {}
        proc = fact.get("procedure") or {}
        if proc.get("method") != "synchro":
            continue
        target_level = _level(facts, extra_code)
        non_tuner = proc.get("non_tuner", "any")
        non_mats = [(seq, v) for seq, v in sorted(state["field"].items())
                    if (non_tuner != "synchro" or
                        (_type(facts, v["code"]) & 8192))]
        for tseq, tv in tuners:
            for nseq, nv in non_mats:
                if tseq == nseq:
                    continue
                if tv["level"] + nv["level"] != target_level:
                    continue
                ns = clone(state)
                if ns["extra"][extra_code] <= 0:
                    continue
                ns["extra"][extra_code] -= 1
                if ns["extra"][extra_code] == 0:
                    del ns["extra"][extra_code]
                for s in (tseq, nseq):
                    mat = ns["field"].pop(s)
                    _add_grave(ns, mat["code"])
                seq = _place_field(ns, extra_code, target_level,
                                   need_center=_center_required(fact),
                                   avoid_center=True)
                if seq is None:
                    continue
                ns["be_material"] = state["be_material"] | {
                    tv["code"], nv["code"]}
                yield ns, {"op": "synchro", "target": extra_code,
                           "materials": [tv["code"], nv["code"]],
                           "tuner": tv["code"], "non_tuner": nv["code"],
                           "zone": seq}


def generate_ops(state, facts):
    seen = set()
    for code in sorted(c for c, n in state["hand"].items() if n > 0):
        for ns, step in _self_special_ops(state, facts, code):
            yield ns, step
        for ns, step in _normal_ops(state, facts, code):
            yield ns, step
    for seq, v in sorted(state["field"].items()):
        code = v["code"]
        fact = facts.get(code) or {}
        for e in fact.get("effects", ()):
            for ns, step in _effect_ops(state, facts, code, e):
                key = (state_key(ns), step.get("op"), step.get("actor"),
                       step.get("target"), step.get("effect_id"))
                if key in seen:
                    continue
                seen.add(key)
                yield ns, step
    for code in sorted(set(state["szone"].values())):
        fact = facts.get(code) or {}
        for e in fact.get("effects", ()):
            for ns, step in _effect_ops(state, facts, code, e):
                key = (state_key(ns), step.get("op"), step.get("actor"),
                       step.get("target"), step.get("effect_id"))
                if key in seen:
                    continue
                seen.add(key)
                yield ns, step
    for loc in ("hand", "grave"):
        for code in sorted(c for c, n in state[loc].items() if n > 0):
            fact = facts.get(code) or {}
            for e in fact.get("effects", ()):
                for ns, step in _effect_ops(state, facts, code, e):
                    key = (state_key(ns), step.get("op"), step.get("actor"),
                           step.get("target"), step.get("effect_id"))
                    if key in seen:
                        continue
                    seen.add(key)
                    yield ns, step
    for ns, step in _synchro_ops(state, facts):
        key = (state_key(ns), step.get("op"), step.get("target"))
        if key not in seen:
            seen.add(key)
            yield ns, step


__all__ = ["generate_ops", "init_state", "state_key", "clone"]
