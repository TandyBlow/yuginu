"""Role decision blocks for analyze_card (starter/extender/static/brick)."""
from .role_context import ROLE_ORDER, _hopt_conflict, _trace_expands
from .role_partners import _has_search_target


def starter_decision(cid, deck, info, results, add):
    s0 = results.get("S0_lone")
    s1 = results.get("S1_filler")
    starter_ev = None
    if s0 and s0.get("effective") and s0.get("trace"):
        access_only = (
            (info["has_search"] or info["has_send"] or info["has_revive"])
            and not (info["has_self_ss"] or info["has_tokens"]
                     or info["has_extra_normal"] or info["has_terminal"]))
        if info["normal_summonable"] and info["has_search"] and \
                not info["has_send"] and \
                "consume_self" not in info["demand_kinds"]:
            access_only = False
        role = "starter_indirect" if access_only else "starter_direct"
        add(role, {"context": "S0_lone", "trace": s0["trace"],
                   "capability": s0["capability"]})
        starter_ev = s0
    elif s1 and s1.get("effective") and s1.get("trace"):
        add("starter_pseudo", {"context": "S1_filler", "trace": s1["trace"],
                               "capability": s1["capability"]})
        starter_ev = s1
    cond_ctx = None
    for n in ("S_field_vs_reveal", "S_field_grave_partner",
              "S_field_hand_partner",
              "S_gy_target_l2", "S_gy_target_archetype",
              "S_extra_field", "S1_partner", "S_grave_target",
              "S5_trap_set", "S_removed_archetype",
              "S4_grave_self"):
        r = results.get(n)
        if r and r.get("effective") and r.get("trace") and \
                r.get("improves", True):
            if n == "S5_trap_set" and not _trace_expands(r["trace"], cid):
                continue
            cond_ctx = n
            break
    if cond_ctx and not starter_ev:
        add("starter_conditional", {
            "context": cond_ctx,
            "partner": results[cond_ctx].get("partner"),
            "trace": results[cond_ctx]["trace"],
            "capability": results[cond_ctx]["capability"]})
        starter_ev = starter_ev or results[cond_ctx]
    return starter_ev, cond_ctx


def extender_decision(cid, deck, results, roles, info, add, starter_ev,
                      cond_ctx):
    s2 = results.get("S2_field_body")
    sp = results.get("S_post_starter")
    if s2 and s2.get("improves") and s2.get("trace"):
        add("extender_pre", {"context": "S2_field_body",
                             "trace": s2["trace"],
                             "capability": s2["capability"]})
    if sp and sp.get("improves") and sp.get("trace"):
        add("extender_post", {"context": "S_post_starter",
                              "trace": sp["trace"],
                              "capability": sp["capability"]})
    for n in ("S4_grave_self", "S_gy_target_l2", "S_gy_target_archetype",
              "S_grave_target", "S1_partner", "S_removed_archetype"):
        r = results.get(n)
        if r and r.get("improves") and r.get("trace") and n not in (
                "S1_partner",):
            if n.startswith("S4") or n.startswith("S_gy") or \
                    n in ("S_grave_target", "S_removed_archetype"):
                add("extender_post", {"context": n, "trace": r["trace"],
                                      "capability": r["capability"]})
    s1p = results.get("S1_partner")
    if s1p and s1p.get("improves") and s1p.get("trace"):
        add("extender_post", {"context": "S1_partner",
                              "trace": s1p["trace"],
                              "capability": s1p["capability"]})
    starter_roles = [x for x in roles if x.startswith("starter_")
                     and x != "starter_extender"]
    ext = "extender_pre" in roles or "extender_post" in roles
    if ext:
        add("extender_any", {"contexts": sorted(
            k for k in ("S2_field_body", "S_post_starter", "S4_grave_self")
            if results.get(k, {}).get("improves"))})
    elif cond_ctx and info.get("has_revive") and \
            cond_ctx in ("S_field_vs_reveal", "S_field_grave_partner",
                         "S_field_hand_partner", "S1_partner",
                         "S_gy_target_l2", "S_gy_target_archetype"):
        add("extender_any", {"context": cond_ctx,
                             "reason": "revive/self-summon from field resource"})
    if starter_roles:
        indep = bool(sp and sp.get("improves") and sp.get("trace"))
        if not indep and s2 and s2.get("trace") and not any(
                x.get("type") in ("normal_summon", "tribute_summon")
                for x in s2["trace"]):
            indep = True
        if ext and indep and not _hopt_conflict(starter_ev, sp):
            add("starter_extender", {"starter": starter_roles,
                                     "extender_contexts": sorted(
                                         k for k in ("S2_field_body",
                                                     "S_post_starter")
                                         if results.get(k, {}).get("improves"))})


def static_decision(cid, deck, info, results, roles, add):
    if info["has_search"]:
        if _has_search_target(cid, deck, info):
            add("search_access", {"reason": "deterministic search target exists"})
    if info["has_draw"]:
        add("random_gain", {"reason": "draw or top-deck randomness"})
    if info["has_support"]:
        add("support", {"reason": "support/protection/utility supply"})
    if info["has_interaction"]:
        add("interaction", {"reason": "interaction/removal/negation effect"})
    if info["has_terminal"] or info.get("search_terminal"):
        add("terminal_resource", {"reason": "terminal/restriction effect",
                                  "search_terminal": info.get("search_terminal")})
    if info["called_by"] or info["grave_usable"] or info.get(
            "reveal_partners") or info["is_extra"] or \
            info.get("extra_summon_effect") or info.get("has_deck_ss") or \
            info.get("has_revive") or roles & {
                "starter_direct", "starter_indirect", "starter_pseudo",
                "starter_conditional", "extender_pre", "extender_post",
                "extender_any"}:
        add("engine_piece", {"called_by": info["called_by"][:6],
                             "grave_usable": info["grave_usable"],
                             "extra_summon_effect": info.get(
                                 "extra_summon_effect"),
                             "has_deck_ss": info.get("has_deck_ss"),
                             "has_revive": info.get("has_revive"),
                             "reveal_partners": info.get(
                                 "reveal_partners", [])[:4]})
    if info["material_for_extra"] or info["is_extra"] and \
            info["extra_material_candidates"]:
        add("material_for_extra", {
            "extra_material_for": info.get("extra_material_for"),
            "extra_material_candidates": info.get(
                "extra_material_candidates", [])[:8]})
    if info["normal_summonable"]:
        add("normal_summon_body", {"reason": "level 1-4 normal summons"})
    if info.get("has_revive"):
        add("revive_utility", {"reason": "revive from grave/removed"})
    ext = "extender_pre" in roles or "extender_post" in roles
    if not ext and ("utility" in info["supply_kinds"] or
                    ("self_summon" in info["supply_kinds"] and
                     info["demand_kinds"] and not roles & {
                         "starter_direct", "starter_indirect",
                         "starter_pseudo", "starter_conditional"})):
        if not ("support" in roles or "interaction" in roles):
            add("support", {"reason": "resource-neutral or utility effect"})
    hand_ctxs = [x for x in ("S0_lone", "S1_filler", "S2_field_body",
                              "S_post_starter", "S_extra_field")
                 if results.get(x)]
    hand_eff = any(results[x].get("improves") or (
        results[x].get("trace") and results[x].get("gain", 0) > 0)
        for x in hand_ctxs)
    if not hand_eff and not (roles & set(ROLE_ORDER[:8])):
        states = ["no_use_in_hand", "no_start_alone"]
        if info["called_by"] or info.get("reveal_partners"):
            states.append("needs_caller")
        if info["deck_target"]:
            states.append("needs_deck_target")
        if info["hopt_keys"] and deck and sum(
                1 for c in deck.get("main") or [] if c == cid) >= 2:
            states.append("duplicate_reduces_use")
        if info["deck_target"] and not info["hand_usable"]:
            states.append("holding_breaks_route")
        if any(results.get(x, {}).get("budget_exhausted") for x in hand_ctxs):
            states.append("budget_exhausted")
        if info["semantic_status"] not in (None, "ok"):
            states.append("semantic_unknown")
        add("hand_brick", {"states": states})
