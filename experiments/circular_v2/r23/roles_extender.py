"""Extender/revive role builders for R23 analyze_card."""
from . import role_contexts as RC
from .roles_helpers import _add, _status


def extender_roles(roles, static, sem, cid, contexts, base_s, v0, v2,
                   vbase, s0, s2, prov_base):
    def used_c(summ):
        return any(step.get("cid") == cid for step in summ["trace"])

    if s2["effective"] and used_c(s2):
        ext = False
        cond = "with an existing body on field"
        own_steps = [st for st in (s2.get("trace") or [])
                     if st.get("cid") == cid]
        effect_used = bool(static["resource_effects"]) or any(
            st.get("type") != "normal_summon" for st in own_steps)
        if not s0["effective"]:
            ext = effect_used and ((not base_s["effective"]) or
                                   RC.vec_better(v2, vbase))
        else:
            ext = effect_used and RC.vec_better(v2, v0)
        if ext:
            _add(roles, "extender_pre", _status(sem), conditions=[cond],
                 evidence=[{"context": "S2_field_body", "trace": s2["trace"],
                            "effective": s2["evidence"],
                            "metrics": s2["metrics"],
                            "baseline": base_s["metrics"]}],
                 provenance=prov_base)
    if contexts.get("S4_grave_self", {}).get("effective") and \
            used_c(contexts["S4_grave_self"]):
        _add(roles, "extender_post", _status(sem),
             conditions=["card in GY with empty field"],
             evidence=[{"context": "S4_grave_self",
                        "trace": contexts["S4_grave_self"]["trace"],
                        "effective": contexts["S4_grave_self"]["evidence"]}],
             provenance=prov_base)
    for t in static["trigger_post"]:
        if t["subtype"] == "gy_self_trigger":
            cond = "requires being sent to GY (self trigger)"
        elif t["subtype"] == "trigger_on_other":
            cond = "triggers on another matching card event"
        else:
            cond = "triggers on own event: %s" % ",".join(t.get("events") or [])
        _add(roles, "extender_post", "conditionally_valid",
             conditions=[cond], evidence=[{"effect": t["eid"],
                                           "kind": t["kind"],
                                           "supplies": t["supplies"],
                                           "demands": t["demands"],
                                           "trigger_filter": t.get(
                                               "trigger_filter")}],
             provenance=prov_base)
    for g in static["gy_active"]:
        if not contexts.get("S4_grave_self", {}).get("effective"):
            _add(roles, "extender_post", "conditionally_valid",
                 conditions=["active effect from GY/banished; setup needed"],
                 evidence=[{"effect": g["eid"], "supplies": g["supplies"],
                            "demands": g["demands"]}],
                 provenance=prov_base)
    if static["revive_effects"]:
        _add(roles, "revive_utility", "conditionally_valid",
             conditions=["requires a target monster in GY/banished",
                         "revives from grave/removed"],
             evidence=[{"effect": e["eid"], "kind": e["kind"],
                        "supplies": e["supplies"], "demands": e["demands"]}
                       for e in static["revive_effects"]],
             provenance=prov_base)
    board_need = False
    last_e = None
    for e in static["resource_effects"]:
        last_e = e
        for d in e.get("demands") or ():
            if d.get("kind") in ("target_zone", "have_zone", "consume_zone",
                                 "field_nonempty") and \
                    set(d.get("zones") or []) & {"mzone", "emz", "szone",
                                                  "fzone", "hand"}:
                board_need = True
    if board_need and not any(k.startswith("starter") for k in roles) and \
            not any(k.startswith("extender") for k in roles):
        _add(roles, "extender_post", "conditionally_valid",
             conditions=["requires a matching card/zone resource on field "
                         "or hand (see compatibility matrix)"],
             evidence=[{"effect": e["eid"], "demands": e["demands"]}
                       for e in static["resource_effects"]],
             provenance=prov_base)
