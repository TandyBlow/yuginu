"""Generic resource/timing constraint scenario built from a discovered state."""
from . import constraints as C
from . import layers as LY
from . import model as M

EVENTS = {"monster_effect": 2, "spell_activation": 1, "trap_activation": 1}
ALL_EVENTS = ["monster_effect", "spell_activation", "trap_activation"]


def _events(cap):
    if cap.kind == "erase":
        return list(ALL_EVENTS)
    if cap.kind != "negate":
        return []
    sc = cap.negate_scope or "omni"
    if sc == "omni":
        return list(ALL_EVENTS)
    if sc == "monster":
        return ["monster_effect"]
    if sc in ("spell", "spell_trap"):
        return ["spell_activation"] + (["trap_activation"]
                                       if sc == "spell_trap" else [])
    if sc == "trap":
        return ["trap_activation"]
    return list(ALL_EVENTS)


def _targets(cap):
    if cap.kind == "discard":
        return {"opp_hand": 1}, False
    tz = str(cap.target_zone or "")
    if cap.target_scope == "all" or cap.target_count == "all":
        return {"opp_monster": 1}, True
    if cap.target_scope == "multi":
        tg = {"opp_monster": 1}
        if "SZONE" in tz or "ONFIELD" in tz:
            tg["opp_szone"] = 1
        if "HAND" in tz:
            tg["opp_hand"] = 1
        return tg, False
    if "HAND" in tz and "MZONE" not in tz:
        return {"opp_hand": 1}, False
    if "SZONE" in tz and "MZONE" not in tz:
        return {"opp_szone": 1}, False
    return {"opp_monster": 1}, False


def scenario(state):
    field = [c for c, n in state["field"].items() if n > 0]
    back = [c for c, n in state["backrow"].items() if n > 0]
    grave = [c for c, n in state["grave"].items() if n > 0]
    hand = [c for c, n in state["hand"].items() if n > 0]
    cards = []
    for cid in field + back:
        for cp in LY.card_caps_field(cid):
            cards.append((cid, cp, "field"))
    for cid in grave:
        for cp in LY.card_caps_grave(cid):
            cards.append((cid, cp, "grave"))
    for cid in hand:
        for cp in LY.card_caps_hand(cid):
            cards.append((cid, cp, "hand"))
    res, actions = {}, []
    for cid in field + back + grave:
        res["src_%d" % cid] = 1
        res["counter_%d" % cid] = 1
        res["material_%d" % cid] = 1
    for cid, cp, zone in cards:
        if not M.is_impedance(cp) and cp.kind != "discard":
            continue
        aid = "%d:%s:%s:%d" % (cid, cp.effect_id, cp.kind, len(actions))
        a = {"id": aid, "kind": cp.kind, "impedance": M.is_impedance(cp),
             "uses": 1, "zone": zone}
        costs = set(cp.costs or ())
        need = {"src_%d" % cid: 1} if zone != "hand" else {}
        cst = {}
        if "release" in costs or "banish" in costs:
            cst["src_%d" % cid] = 1
        if "remove_counter" in costs:
            cst["counter_%d" % cid] = 1
        if "detach" in costs:
            cst["material_%d" % cid] = 1
        if need:
            a["requires_resources"] = need
        if cst:
            a["costs"] = cst
        ev = _events(cp)
        if cp.kind == "negate" or cp.kind == "erase":
            a["event_options"] = ev
            if cp.negate_mode:
                a["negate_mode"] = cp.negate_mode
            if cp.negate_scope:
                a["negate_scope"] = cp.negate_scope
            if cp.hardness:
                a["hardness"] = cp.hardness
        elif cp.kind == "removal" and cp.state == "conditional_on_event":
            a["event_options"] = list(ALL_EVENTS)
        if cp.kind == "discard":
            a["kind"] = "discard"
        if cp.kind == "removal":
            tg, allf = _targets(cp)
            a["targets"] = tg
            if allf:
                a["targets_all"] = True
        if cp.kind == "discard":
            a["targets"] = {"opp_hand": 1}
        if cp.uses == "once_per_turn":
            a["group"] = "%d:%s" % (cid, cp.effect_id)
            a["group_limit"] = 1
        actions.append(a)
    return {
        "name": "discovered_state",
        "actions": actions,
        "initial_resources": res,
        "events": dict(EVENTS),
        "targets": {"opp_monster": 3, "opp_szone": 1, "opp_hand": 5},
        "assumptions": [
            "generic opponent event profile: 2 monster, 1 spell, 1 trap",
            "xyz material/counter availability modeled as one unit per source",
            "battle-phase/quick timing not enforced beyond event availability",
        ],
    }


def assess(state):
    sc = scenario(state)
    m = C.all_metrics(sc)
    return {
        "actions": len(sc["actions"]),
        "independent_effect_units": m["independent_effect_units"],
        "independent_uses_upper": m["independent_uses_upper"],
        "co_usable": m["co_usable"]["max_impedance"],
        "temporal": m["temporal"]["max_impedance"],
        "opponent_realized": m["opponent_realized"]["max_impedance"],
        "resolved": m["resolved"]["max_impedance"],
        "sequences": {
            "co_usable": m["co_usable"]["sequence"],
            "temporal": m["temporal"]["sequence"],
            "opponent_realized": m["opponent_realized"]["sequence"],
            "resolved": m["resolved"]["sequence"],
        },
        "scenario": sc,
    }
