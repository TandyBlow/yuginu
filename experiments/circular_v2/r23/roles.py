"""Dynamic multi-role classification for a card in a deck context."""
from . import effect_parse as EP
from . import identity as ID
from . import role_scan as RS
from . import role_contexts as RC
from . import contexts as CTX

_ROLE_ORDER = ("starter_direct", "starter_pseudo", "starter_indirect",
               "starter_conditional", "extender_pre", "extender_post",
               "plus_earner", "search_access", "revive_utility",
               "interaction", "utility", "material_for_extra",
               "normal_summon_body", "engine_piece", "brick_in_hand")


def _status(sem):
    return "confirmed" if sem == "ok" else "conditionally_valid"


def _add(roles, name, status, conditions=None, evidence=None,
         provenance=None):
    roles.setdefault(name, {"status": status, "conditions": [],
                            "evidence": [], "provenance": []})
    r = roles[name]
    for c in conditions or ():
        if c not in r["conditions"]:
            r["conditions"].append(c)
    for e in evidence or ():
        r["evidence"].append(e)
    for p in provenance or ():
        if p not in r["provenance"]:
            r["provenance"].append(p)


def _partner_candidates(cid, deck, hf, limit=2):
    out = []
    for c in sorted(set(deck.get("main") or [])):
        if c == cid:
            continue
        if ID.match_filter(ID.identity(c), hf or {}):
            out.append(c)
            if len(out) >= limit:
                break
    return out


def analyze_card(cid, deck_name="", deck=None, depth=5, budget=350,
                 choice_cap=4, include_s6=False):
    cid = int(cid)
    if deck is None:
        from . import decks as D
        deck = D.load_deck(deck_name)
    cs = EP.card_semantics(cid)
    ident = cs["identity"]
    flags = ident["flags"]
    static = RS.scan_card(cid, deck, cs)
    sem = static["semantic_status"]
    roles, contexts, counter = {}, {}, []
    trunc_any = [False]

    def run_ctx(name, partner=None, stop=True):
        res = RC.run(name, cid, deck, depth=depth, budget=budget,
                     choice_cap=choice_cap, partner=partner)
        summ = RC.summarize(res, cid)
        key = name if partner is None else "%s+%s" % (name, partner)
        contexts[key] = summ
        if summ["budget_exhausted"] or summ["depth_exhausted"]:
            trunc_any[0] = True
        if not summ["effective"]:
            counter.append({"context": key, "result": "no_effective_path",
                            "truncated": summ["truncated"],
                            "nodes": summ["nodes"]})
        return res, summ

    r0, s0 = run_ctx("S0_lone")
    r1, s1 = run_ctx("S1_filler")
    r2, s2 = run_ctx("S2_field_body")
    base_s, base_r = RC.baseline_s2(cid, deck, depth=depth, budget=budget,
                                    choice_cap=choice_cap)
    contexts["baseline_S2_body_only"] = base_s
    if RC.has_grave_effect(cs):
        run_ctx("S4_grave_self")
    if RC.needs_grave_context(cs):
        run_ctx("S3_grave_body")
    if flags.get("trap") or (static["gy_active"]) or \
            (flags.get("monster") and any(e.get("active") and
                                          "mzone" in (e.get("zones") or [])
                                          for e in cs.get("effects") or [])):
        run_ctx("S5_trap_set")
    if "从额外卡组特殊召唤的怪兽" in (ident.get("desc") or ""):
        run_ctx("S_extra_field")
    if include_s6:
        run_ctx("S6_five_hand")
    if s0["effective"]:
        run_ctx("S_extra_removed")

    v0, v2 = RC.vec_resource(r0), RC.vec_resource(r2)
    vbase = RC.vec_resource(base_r)
    prov_base = [{"source": "r12:index_v2" if cs.get("indexed") else "none",
                  "v2_path": "script/c%d.lua" % cid,
                  "materials": bool(cs.get("materials"))}]
    # starter
    if s0["effective"]:
        first = (s0["trace"] or [{}])[0]
        feff = None
        if first.get("cid") == cid and first.get("eid"):
            feff = next((e for e in cs.get("effects") or ()
                         if e.get("eid") == first["eid"]), None)
        fkinds = set()
        if feff:
            fkinds = {s.get("kind") for s in feff.get("supplies") or ()}
        indirect = bool(feff) and fkinds and fkinds <= {"send_to_grave"}
        rname = "starter_indirect" if indirect else "starter_direct"
        conds = (["deterministic; relies on another card's GY/sent resource"]
                 if indirect else
                 ["single card in hand, empty field/GY",
                  "deterministic (no draw reliance)"])
        _add(roles, rname, _status(sem), conditions=conds,
             evidence=[{"context": "S0_lone", "trace": s0["trace"],
                        "effective": s0["evidence"],
                        "metrics": s0["metrics"]}],
             provenance=prov_base)
    elif s1["effective"]:
        generic = any(x.get("generic") for x in static["hand_cost_filters"])
        cond = ("requires one generic hand card as cost/context"
                if generic else "requires one extra hand card in context")
        _add(roles, "starter_pseudo", "conditionally_valid",
             conditions=[cond], evidence=[
                 {"context": "S1_filler", "trace": s1["trace"],
                  "effective": s1["evidence"], "metrics": s1["metrics"]},
                 {"counterexample": "S0_lone did not reach effective resource",
                  "context": "S0_lone"}],
             provenance=prov_base)
        counter.append({"context": "S0_lone->S1_filler",
                        "result": "direct_starter_refuted",
                        "cost_condition": cond})
    else:
        hfs = [x for x in static["hand_cost_filters"]
               if not x.get("generic")]
        partner_found = False
        for hf in hfs[:2]:
            for partner in _partner_candidates(cid, deck, hf["filter"],
                                               limit=2):
                rp, sp = run_ctx("S1_partner", partner=partner)
                if sp["effective"]:
                    name = ID.name(partner)
                    _add(roles, "starter_pseudo", "conditionally_valid",
                         conditions=[
                             "requires hand partner matching: " +
                             ID.describe_filter_zh(hf["filter"]),
                             "partner used: %s (%s)" % (name, partner)],
                         evidence=[{"context": "S1_partner+%s" % partner,
                                    "trace": sp["trace"],
                                    "effective": sp["evidence"],
                                    "metrics": sp["metrics"],
                                    "effect": hf.get("eid")}],
                         provenance=prov_base)
                    partner_found = True
                    break
            if partner_found:
                break
        if not partner_found and flags.get("trap") and \
                contexts.get("S5_trap_set", {}).get("effective"):
            sp = contexts["S5_trap_set"]
            _add(roles, "starter_conditional", "conditionally_valid",
                 conditions=["trap must be set for a prior turn"],
                 evidence=[{"context": "S5_trap_set", "trace": sp["trace"],
                            "effective": sp["evidence"],
                            "metrics": sp["metrics"]}],
                 provenance=prov_base)
    # extenders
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
    for e in static["resource_effects"]:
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
    # plus / search / interaction / utility
    if static["plus_earner"]:
        eids = {e["eid"] for e in static["plus_earner"]}
        observed = any(
            step.get("cid") == cid and step.get("eid") in eids
            for s in contexts.values() for step in s.get("trace") or [])
        st = "confirmed" if observed else "conditionally_valid"
        _add(roles, "plus_earner", st,
             conditions=[] if observed else ["effect activation context needed"],
             evidence=[{"effect": e["eid"], "draws": e.get("draws"),
                        "supplies": e["supplies"], "demands": e["demands"]}
                       for e in static["plus_earner"]],
             provenance=prov_base)
    search_effs = [e for e in static["resource_effects"]
                   if any(s.get("kind") == "search"
                          for s in e.get("supplies") or ())]
    if search_effs:
        _add(roles, "search_access", "conditionally_valid",
             conditions=["requires a matching target in the deck"],
             evidence=[{"effect": e["eid"], "supplies": e["supplies"],
                        "demands": e["demands"]} for e in search_effs],
             provenance=prov_base)
    if static["interaction"]:
        conf = all(not e.get("needs_window") for e in static["interaction"]) \
            and sem == "ok"
        _add(roles, "interaction", "confirmed" if conf
             else "conditionally_valid",
             conditions=[c for e in static["interaction"]
                         for c in ("reaction/chain window"
                                   if e.get("needs_window") else None,)
                         if c],
             evidence=[{"effect": e["eid"], "kind": e["kind"],
                        "supplies": e["supplies"], "demands": e["demands"],
                        "conditions": e["conditions"]}
                       for e in static["interaction"]],
             provenance=prov_base)
    if static["utility"]:
        _add(roles, "utility", "conditionally_valid",
             evidence=[{"effect": e["eid"], "kind": e["kind"],
                        "supplies": e["supplies"], "demands": e["demands"]}
                       for e in static["utility"]],
             provenance=prov_base)
    if static["material_matches"]:
        _add(roles, "material_for_extra", "confirmed",
             conditions=["identity matches extra-deck material requirement"],
             evidence=static["material_matches"][:8],
             provenance=[{"source": "identity+materials parser"}])
    if static["normal_summonable"]:
        _add(roles, "normal_summon_body", "confirmed",
             conditions=["can be normal summoned as a body"],
             evidence=[{"level": ident.get("level"), "atk": ident.get("atk"),
                        "race": ident.get("race"), "attr": ident.get("attr")}],
             provenance=[{"source": "identity"}])
    any_hand_effective = any(contexts.get(k, {}).get("effective")
                             for k in ("S0_lone", "S1_filler",
                                       "S2_field_body", "S4_grave_self",
                                       "S5_trap_set"))
    if static["accessed_by"]:
        _add(roles, "engine_piece", "conditionally_valid",
             conditions=["accessed by another card in this deck"],
             evidence=static["accessed_by"][:12],
             provenance=prov_base)
        hand_roles = {k for k in roles if k.startswith("starter") or
                      k in ("extender_pre", "extender_post", "plus_earner",
                            "search_access", "revive_utility", "interaction",
                            "utility")}
        # gy-trigger-only extenders still count as bricks when drawn
        gy_only = all("GY" in c or "sent to GY" in c or "active effect from"
                      in c or "requires a matching card/zone" in c
                      for r in roles.values() for c in r["conditions"]) \
            if hand_roles else False
        if not any_hand_effective and (not hand_roles or
                                       (roles.get("extender_post") and
                                        not (hand_roles - {"extender_post"}))):
            _add(roles, "brick_in_hand", "conditionally_valid",
                 conditions=["no standalone effective transition observed "
                             "from hand/field contexts",
                             "contributes from deck/GY/material as engine "
                             "piece only"],
                 evidence=[{"accessed_by": static["accessed_by"][:6],
                            "material_matches": static["material_matches"][:4],
                            "tested_contexts": [
                                k for k in contexts if k.startswith("S")]}],
                 provenance=prov_base)
    # overall status
    statuses = {r["status"] for r in roles.values()}
    if "confirmed" in statuses:
        overall = "confirmed"
    elif "conditionally_valid" in statuses:
        overall = "conditionally_valid"
    elif trunc_any[0]:
        overall = "budget_exhausted"
    elif sem == "unindexed":
        overall = "semantic_unsupported"
    elif sem == "partial":
        overall = "insufficient_info"
    elif not static["has_any_effect_data"] and static["n_effects"] > 0:
        overall = "insufficient_info"
    else:
        overall = "no_evidence"
    ordered = {k: roles[k] for k in _ROLE_ORDER if k in roles}
    for k in roles:
        if k not in ordered:
            ordered[k] = roles[k]
    return {
        "card": cid, "name": ident.get("name"), "deck": deck_name,
        "identity": {k: ident.get(k) for k in
                     ("level", "rank", "link", "race", "attr", "atk", "def",
                      "archetypes", "flags", "setcode")},
        "roles": ordered,
        "role_names": list(ordered.keys()),
        "starter": any(k.startswith("starter") for k in ordered),
        "extender": any(k.startswith("extender") for k in ordered),
        "starter_extender": any(k.startswith("starter") for k in ordered)
        and any(k.startswith("extender") for k in ordered),
        "contexts": contexts,
        "counterexamples": counter,
        "overall_status": overall,
        "semantic_status": sem,
        "indexed": cs.get("indexed"),
        "v2_present": cs.get("v2_present"),
        "unmodeled": static["unmodeled"],
        "unknown_triggers": static["unknown_triggers"],
        "unknown_note": ("未观测到路径不等同于无价值；"
                         "引擎仅对已建模语义与已探索上下文给出判断。"),
    }
