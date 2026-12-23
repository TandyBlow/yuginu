"""Pendulum material redirect and effect operators."""
import itertools
from collections import Counter
from ..r8 import effect_support as ES
from ..r8 import state as st8
from . import pendulum as P

BASE_EFFECT_OPS = None

def _redirect_pendulum(prev, ns, step, facts):
    op = step.get("op")
    codes = []
    if op in ("synchro", "link"):
        codes += [int(x) for x in step.get("materials") or ()]
    if op == "normal_summon":
        codes += [int(x) for x in step.get("tribute_codes") or ()]
    if op in ("special_summon", "self_summon") and \
            step.get("cost_from") in ("LOCATION_MZONE", "field", "mzone") and \
            step.get("cost") is not None:
        codes.append(int(step["cost"]))
    if op == "send_to_grave" and step.get("from") in (
            "LOCATION_MZONE", "field", "mzone"):
        codes.append(int(step.get("target") or 0))
    if not codes:
        return
    prev_field = Counter(v["code"] for v in prev["field"].values())
    moved = []
    for c in codes:
        if prev_field.get(c, 0) <= 0 or not P.is_pendulum(facts, c):
            continue
        if ns["grave"].get(c, 0) > prev["grave"].get(c, 0):
            ns["grave"][c] -= 1
            if ns["grave"][c] == 0:
                del ns["grave"][c]
            ns["extra_faceup"][c] += 1
            moved.append(c)
    if moved:
        step["extra_faceup_moved"] = sorted(set(moved))

def _proc_ops(state, facts, code, e, forbidden):
    req = (e.get("proc_summon") or {}).get("required_types") or []
    srcs = [s for s in ("extra", "grave") if state[s].get(code, 0) > 0]
    if not srcs:
        return
    def typ(c):
        db = ((facts.get(c) or {}).get("db")) or {}
        return int(db.get("type", 0))
    pools = {t: [] for t in req}
    for seq, v in state["field"].items():
        for t in req:
            if typ(v["code"]) & t:
                pools[t].append(("field", seq, int(v["code"])))
    for c, n in state["grave"].items():
        if n > 0:
            for t in req:
                if typ(c) & t:
                    pools[t].append(("grave", None, int(c)))
    if any(not pools[t] for t in req):
        return
    for combo in itertools.product(*[pools[t] for t in req]):
        ns = st8.clone(state)
        ok = True
        for loc, seq, c in combo:
            if loc == "field":
                if seq not in ns["field"]:
                    ok = False
                    break
                ns["field"].pop(seq)
                ns["extra"][c] += 1
            else:
                if ns["grave"].get(c, 0) <= 0:
                    ok = False
                    break
                ns["grave"][c] -= 1
                if ns["grave"][c] == 0:
                    del ns["grave"][c]
                ns["extra"][c] += 1
        if not ok:
            continue
        for src in srcs:
            ns2 = st8.clone(ns)
            if ns2[src].get(code, 0) <= 0:
                continue
            ns2[src][code] -= 1
            if ns2[src][code] == 0:
                del ns2[src][code]
            zone = st8.place_field(
                ns2, code, P.level_of(facts, code), avoid_center=True)
            if zone is None:
                continue
            mats = sorted(int(x[2]) for x in combo)
            yield ns2, {"op": "proc_summon", "actor": code, "target": code,
                        "from": src, "zone": zone, "materials": mats,
                        "effect_id": e.get("id"),
                        "desc_idx": e.get("desc_idx")}
def effect_ops_r11(state, facts, code, e, forbidden=frozenset()):
    if code in forbidden:
        return
    if ES.effect_used(state, code, e):
        return
    if not P.can_use_effect(state, facts, code, e):
        return
    actions = e.get("actions") or ()
    if "pzone_destroy_draw" in actions:
        pz = state.get("pzone") or {}
        slot = next((s for s, c in pz.items() if int(c) == int(code)), None)
        if slot is None:
            return
        ns = st8.clone(state)
        del ns["pzone"][slot]
        ns["extra_faceup"][code] += 1
        step = {"op": "pzone_destroy_draw", "actor": code, "target": code,
                "effect_id": e.get("id"), "desc_idx": e.get("desc_idx"),
                "draw_n": int(e.get("draw_n") or 2),
                "discard_n": int(e.get("discard_n") or 1)}
        yield ES.finish_effect(ns, e, step)
        return
    if "proc_summon" in actions:
        for ns, step in _proc_ops(state, facts, code, e, forbidden):
            yield ES.finish_effect(ns, e, step)
        return
    if "special_summon" in actions and e.get("pendulum_self_destroy"):
        pz = state.get("pzone") or {}
        slot = next((s for s, c in pz.items() if int(c) == int(code)), None)
        if slot is None:
            return
        ns = st8.clone(state)
        del ns["pzone"][slot]
        ns["extra_faceup"][code] += 1
        step = {"op": "pzone_destroy", "actor": code, "target": code,
                "effect_id": e.get("id"), "desc_idx": e.get("desc_idx")}
        yield ES.finish_effect(ns, e, step)
        sel = e.get("selection")
        if sel:
            for target in P.select_candidates(ns, facts, sel, actor=code):
                ns2 = st8.clone(ns)
                moved = None
                for loc in sel.get("locations") or ():
                    if st8.take(ns2, loc, target):
                        moved = loc
                        break
                if moved is None:
                    continue
                zone = st8.place_field(ns2, target,
                                       P.level_of(facts, target),
                                       avoid_center=True)
                if zone is None:
                    continue
                step2 = {"op": "special_summon", "actor": code,
                         "target": target, "zone": zone, "from": moved,
                         "position": 1, "effect_id": e.get("id"),
                         "desc_idx": e.get("desc_idx"), "from_pzone": True,
                         "extra_faceup_moved": [int(code)]}
                yield ES.finish_effect(ns2, e, step2)
        return
    acts = set(actions)
    if (e.get("trigger_extra_faceup") or e.get("pzone_effect")) and \
            "to_hand" in acts and e.get("selection") and \
            "LOCATION_DECK" not in (e["selection"].get("locations") or ()) and \
            not (acts & {"special_summon", "place_zone", "send_to_grave"}):
        sel = e["selection"]
        for ns0, cinfo in ES.cost_states(state, facts, code, e):
            for target in P.select_candidates(ns0, facts, sel, actor=code):
                ns2 = st8.clone(ns0)
                moved = None
                for loc in sel.get("locations") or ():
                    if st8.take(ns2, loc, target):
                        moved = loc
                        break
                if moved is None:
                    continue
                ns2["hand"][target] += 1
                step = {"op": "recover", "actor": code, "target": target,
                        "from": moved, "effect_id": e.get("id"),
                        "desc_idx": e.get("desc_idx")}
                if cinfo:
                    step.update(cinfo)
                yield ES.finish_effect(ns2, e, step)
        return
    for ns, step in BASE_EFFECT_OPS(state, facts, code, e, forbidden):
        if e.get("cost_banish_deck") and \
                sum(state["deck"].values()) < int(e["cost_banish_deck"]):
            continue
        if e.get("self_destroy"):
            slots = [s for s, v in ns["field"].items() if v["code"] == code]
            if not slots:
                continue
            ns2 = st8.clone(ns)
            del ns2["field"][slots[0]]
            step = dict(step)
            if P.is_pendulum(facts, code):
                ns2["extra_faceup"][code] += 1
                step["extra_faceup_moved"] = [int(code)]
            else:
                st8.add_grave(ns2, code)
            step["self_destroy"] = True
            yield ns2, step
            continue
        yield ns, step
