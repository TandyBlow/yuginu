"""R10 resource-flow simulation: R9 semantics plus multi-target step add."""
from ..card_data import FILLERS
from ..r9.resource_flow import FlowLedger, _loc

FILLER_SET = set(int(x) for x in FILLERS)
INITIAL_LOCS = ("hand", "deck", "extra")


def _effect_actions(facts, actor, effect_id):
    fact = facts.get(int(actor or 0)) or {}
    for e in fact.get("effects", ()):
        if e.get("id") == effect_id:
            return list(e.get("actions") or ()), e
    return [], None


def simulate(spec, plan, facts):
    led = FlowLedger(spec, facts)
    for i, step in enumerate(plan or ()):
        op = step.get("op")
        actor = step.get("actor")
        target = step.get("target")
        if op == "self_special":
            led.move("hand", "field", actor, i, op, role="self_special",
                     zone=step.get("zone"))
        elif op == "normal_summon":
            trib_codes = step.get("tribute_codes") or []
            trib_zones = step.get("tributes") or []
            for j, code in enumerate(trib_codes):
                z = trib_zones[j] if j < len(trib_zones) else None
                inst, ev = led.consume_field(code, i, op, "tribute", zone=z)
                led.produce("grave", code, inst, step=i, op=op,
                            role="tribute", ev=ev)
            led.move("hand", "field", actor, i, op, role="normal_summon",
                     zone=step.get("zone"))
            led.normal_rights += 1
        elif op in ("activate_szone", "set_szone"):
            led.move("hand", "szone", target or actor, i, op, role=op,
                     zone=step.get("szone_seq"))
        elif op == "place_zone":
            led.move(_loc(step.get("from")) or "deck", "szone", target, i, op,
                     role="place_zone", zone=step.get("szone_seq"))
        elif op == "search":
            if step.get("cost_detach"):
                led.detach(step.get("cost_detach"), i, op)
            led.move("deck", "hand", target, i, op, role="search")
        elif op in ("special_summon", "self_summon"):
            acts, e = _effect_actions(facts, actor, step.get("effect_id"))
            if step.get("cost") is not None:
                cost = int(step["cost"])
                cfrom = _loc(step.get("cost_from")) or "hand"
                to = "removed" if "cost_banish" in acts else "grave"
                if int(cost) in FILLER_SET:
                    led.filler_costs.append({
                        "step": i, "op": op, "code": cost, "from": cfrom,
                        "effect_id": step.get("effect_id")})
                led.move(cfrom, to, cost, i, op, role="cost")
            led.move(_loc(step.get("from")) or "hand", "field", target, i, op,
                     role=op, zone=step.get("zone"))
        elif op == "send_to_grave":
            led.move(_loc(step.get("from")) or "hand", "grave", target, i, op,
                     role="send_to_grave")
            if step.get("add_target") is not None:
                led.move(_loc(step.get("add_from")) or "deck", "hand",
                         int(step["add_target"]), i, op, role="add_to_hand")
        elif op == "recover":
            led.move("grave", "hand", target or actor, i, op, role="recover")
        elif op in ("synchro", "link"):
            for mat in step.get("materials") or ():
                inst, ev = led.consume_field(mat, i, op, "material")
                led.produce("grave", mat, inst, step=i, op=op,
                            role="material", ev=ev)
            led.move("extra", "field", target, i, op, role=op,
                     zone=step.get("zone"))
        elif op == "xyz":
            mats = []
            for mat in step.get("materials") or ():
                inst, ev = led.consume_field(mat, i, op, "material")
                ev["to"] = "overlay"
                mats.append(inst)
            led.move("extra", "field", target, i, op, role=op,
                     zone=step.get("zone"))
            led.field[int(step.get("zone") or 0)]["materials"] = mats
        elif op == "level_change":
            pass
        else:
            led.errors.append({"step": i, "op": op, "error": "unhandled_op"})
        if step.get("effect_id") is not None:
            led.effect_uses.append({"step": i, "actor": actor,
                                    "effect_id": step.get("effect_id"),
                                    "op": op})
    return led


def summarize(led):
    hand_req = {str(c): int(n) for c, n in sorted(led.required["hand"].items())
                if int(c) not in FILLER_SET and int(n) > 0}
    deck_req = {str(c): int(n) for c, n in sorted(led.required["deck"].items())
                if int(c) not in FILLER_SET and int(n) > 0}
    extra_req = {str(c): int(n) for c, n in sorted(led.required["extra"].items())
                 if int(n) > 0}
    return {
        "hand_requirements": hand_req,
        "deck_requirements": deck_req,
        "extra_requirements": extra_req,
        "normal_summon_rights": led.normal_rights,
        "filler_cost_placeholders": list(led.filler_costs),
        "generic_hand_costs": led.generic_costs,
        "flow_errors": led.errors,
        "events": led.events,
        "effect_uses": led.effect_uses,
        "final_field": {str(k): v["code"] for k, v in sorted(led.field.items())},
        "final_szone": {str(k): v["code"] for k, v in sorted(led.szone.items())},
        "final_grave": {str(k): int(v) for k, v in sorted(led.stock["grave"].items())},
        "required_within_initial": {
            loc: all(led.required[loc][c] <= led.initial[loc][c]
                     for c in led.required[loc])
            for loc in INITIAL_LOCS},
    }
