"""Effect semantics assembly from analysed handlers."""
from .extract_sem_helpers import (_PASSIVE_CAPS, _self_locations,
                                  _mandatory_for, _exists_req,
                                  _trigger_requirements)


def _effect_semantics(eff, an, meta, ctx, cmap):
    reqs, provs, unres, approx = [], [], [], []
    role_c = an.get("condition") or {}
    role_t = an.get("target") or {}
    role_k = an.get("cost") or {}
    role_o = an.get("operation") or {}
    role_v = an.get("value") or {}

    # ---- requirements: trigger event ----
    preds = _trigger_requirements(eff, role_c, cmap, reqs, unres)

    # ---- condition predicates ----
    pred_attrs = []
    for p in preds:
        if p["pred"] == "event_actor":
            pred_attrs.append({"pred": "event_actor", "subject": p["subject"],
                               "relation": p["relation"]})
        elif p["pred"] == "phase":
            reqs.append({"kind": "phase", "phases": p["phases"],
                         "role": "condition", "rule": "v2:phase_const"})
        elif p["pred"] == "turn_player":
            reqs.append({"kind": "turn_player", "relation": p.get("relation"),
                         "role": "condition", "rule": "v2:turn_player"})
        elif p["pred"] in ("event_actor",):
            pass
        elif p["pred"] in ("reason_types", "reason_active_types",
                           "reason_categories", "reason_codes",
                           "reason_setcards", "reason_flags"):
            reqs.append({"kind": "event_reason", "pred": p["pred"],
                         "values": p.get("values") or p.get("flags"),
                         "role": "condition", "rule": "v2:reason_filter"})
        else:
            reqs.append({"kind": p["pred"], "params": p,
                         "role": "condition", "rule": "v2:predicate"})
    if pred_attrs:
        for r in reqs:
            if r.get("kind") in ("event", "event_any"):
                r["event_actor_checks"] = pred_attrs
    if role_o.get("missing"):
        unres.append({"code": "missing_operation",
                      "detail": role_o.get("ref")})
    if role_o.get("choices"):
        approx.append({"rule": "operation_has_choice",
                       "choices": role_o["choices"]})

    # ---- condition + target-feasibility + cost-feasibility requirements ----
    for c in role_c.get("constraints") or ():
        reqs.append(_exists_req(c, "condition", "v2:condition_group"))
    for role, block in (("target", role_t), ("cost", role_k)):
        for c in block.get("feasibility_constraints") or ():
            reqs.append(_exists_req(c, role, "v2:chk0_group"))
    for p in role_t.get("feasibility_predicates") or ():
        if p.get("pred") != "event_actor":
            reqs.append({"kind": p["pred"], "params": p,
                         "role": "target", "rule": "v2:chk0_predicate"})
    for p in role_k.get("feasibility_predicates") or ():
        if p.get("pred") != "event_actor":
            reqs.append({"kind": p["pred"], "params": p,
                         "role": "cost", "rule": "v2:chk0_predicate"})
    # ---- costs ----
    for c in role_k.get("costs") or ():
        reqs.append({"kind": "cost", "cost": c.get("cost"),
                     "target": c.get("target") or [],
                     "span": c.get("span"), "role": "cost",
                     "rule": "v2:cost_handler"})
    for role in ("target", "operation"):
        blk = role_t if role == "target" else role_o
        for c in blk.get("target_constraints") or ():
            reqs.append(_exists_req(c, "target_select", "v2:target_select"))
    # ---- activation location + trap readiness ----
    locs = _self_locations(eff, meta, role_c, ctx)
    if locs:
        reqs.append({"kind": "self_location", "locations": locs,
                     "role": "activation", "rule": "v2:range_or_kind"})
    if (int(meta.get("type", 0)) & 0x4) and eff.get("kind") == "activate":
        prior = not ("EFFECT_FLAG_SET_AVAILABLE" in
                     (eff.get("properties") or ()))
        reqs.append({"kind": "trap_ready", "needs_prior_turn": prior,
                     "role": "activation", "rule": "v2:trap_rule"})
    # ---- provisions from operations ----
    mand = _mandatory_for(eff, role_o)
    ops = list(role_o.get("ops") or ())
    for o in ops:
        op = o.get("op")
        if op == "negate_summon":
            provs.append({"kind": "capability", "name": "negate_summon",
                          "mode": o.get("mode"), "actor": "self",
                          "mandatory": mand, "role": "operation",
                          "span": o.get("span"), "rule": "v2:NegateSummon"})
        elif op in ("negate_activation", "negate_effect",
                    "negate_related_chain", "negate_attack"):
            provs.append({"kind": "capability", "name": op, "actor": "self",
                          "mandatory": mand, "role": "operation",
                          "span": o.get("span"),
                          "rule": "v2:" + o.get("call", "")})
        elif op == "raise_event":
            provs.append({"kind": "event", "event": o.get("event"),
                          "actor": "chain_disabler"
                          if o.get("actor_slot") == "CHAININFO_DISABLE_PLAYER"
                          else "self", "role": "operation",
                          "span": o.get("span"), "rule": "v2:RaiseEvent"})
        elif op == "grant_effect":
            if o.get("target") != "self":
                provs.append({"kind": "capability", "name": "grant_effect",
                              "target": o.get("target"), "actor": "self",
                              "role": "operation", "span": o.get("span"),
                              "rule": "v2:RegisterEffect"})
        else:
            tgt = o.get("target") or {}
            t0 = tgt[0] if isinstance(tgt, list) and tgt else (tgt or {})
            provs.append({"kind": "op", "op": op,
                          "target": t0,
                          "controller": o.get("controller") or
                          (t0 or {}).get("controller"),
                          "actor": o.get("actor"),
                          "from": t0.get("locations") or [],
                          "to": t0.get("controller") or o.get("controller"),
                          "mode": o.get("mode"),
                          "span": o.get("span"),
                          "rule": "v2:duel_call"})
    for ev_op in ops:
        if ev_op.get("op") == "raise_event":
            continue
        ev_list = ev_op.get("events") or []
        actor = "self"
        if ev_op.get("op") == "special_summon" and ev_op.get("actor") in (
                "self", "opponent"):
            actor = ev_op["actor"]
        for ev in ev_list:
            provs.append({"kind": "event", "event": ev, "actor": actor,
                          "mandatory": mand, "role": "operation",
                          "span": ev_op.get("span"),
                          "rule": "v2:engine_event"})
    # ---- passive special codes ----
    for sc in eff.get("special_codes") or ():
        if sc in _PASSIVE_CAPS:
            name, _ = _PASSIVE_CAPS[sc]
            scope = "self_card" if eff.get("kind") == "single" else "player"
            provs.append({"kind": "capability", "name": name,
                          "scope": scope, "actor": "self",
                          "mandatory": mand, "role": "continuous",
                          "rule": "v2:special_code", "code": sc})
        elif sc == "EFFECT_SPSUMMON_CONDITION":
            provs.append({"kind": "restriction", "name": "special_summon_block",
                          "scope": "self_card", "role": "intrinsic",
                          "rule": "v2:spsummon_condition"})
        elif sc.startswith("EFFECT_"):
            provs.append({"kind": "passive_effect", "code": sc,
                          "actor": "self", "role": "continuous",
                          "rule": "v2:special_code"})
    for prop in eff.get("properties") or ():
        if prop == "EFFECT_FLAG_SET_AVAILABLE":
            provs.append({"kind": "property", "name": "set_available",
                          "role": "activation", "rule": "v2:property"})
    return {"requirements": reqs, "provisions": provs,
            "unresolved": unres, "approximations": approx,
            "mandatory": mand, "locations": locs}
