"""Helpers for context-scoped role checks and confusion metrics."""

STATIC_ROLES = {
    "search_access", "random_gain", "engine_piece", "material_for_extra",
    "support", "interaction", "terminal_resource", "normal_summon_body",
}


def _ev_contexts(evs):
    out = set()
    for e in evs or ():
        if not isinstance(e, dict):
            continue
        if e.get("context"):
            out.add(e["context"])
        for c in e.get("contexts") or ():
            out.add(c)
        for c in e.get("extender_contexts") or ():
            out.add(c)
    return out


def context_roles(analysis, ctx):
    """Roles justified by the requested state/context."""
    roles = set()
    evidence = analysis.get("evidence") or {}
    for r in analysis.get("roles") or ():
        if r in STATIC_ROLES:
            roles.add(r)
    for r in ("starter_direct", "starter_indirect", "starter_pseudo",
              "starter_conditional"):
        if r in analysis.get("roles") or r in evidence:
            if ctx in _ev_contexts(evidence.get(r)):
                roles.add(r)
    latent_ctx = {"S0_lone", "S1_filler", "S1_partner"}
    for r in ("extender_pre", "extender_post"):
        evs = _ev_contexts(evidence.get(r))
        if ctx in evs or (ctx in latent_ctx and evs & {
                "S2_field_body", "S_post_starter"}):
            roles.add(r)
    if "extender_any" in evidence:
        evs = _ev_contexts(evidence.get("extender_any"))
        if ctx in evs or (ctx in latent_ctx and evs & {
                "S2_field_body", "S_post_starter"}) or (
                ctx in ("S_grave_target", "S_gy_target_l2",
                        "S_gy_target_archetype", "S_removed_archetype",
                        "S4_grave_self") and ctx in evs):
            roles.add("extender_any")
    if "starter_extender" in evidence and roles & {
            "starter_direct", "starter_indirect", "starter_pseudo"}:
        evs = _ev_contexts(evidence.get("starter_extender"))
        if not evs or ctx in evs or ctx in latent_ctx:
            roles.add("starter_extender")
    if "revive_utility" in analysis.get("roles") or \
            "revive_utility" in evidence:
        gravish = {"S_grave_target", "S4_grave_self", "S_gy_target_l2",
                   "S_gy_target_archetype", "S_removed_archetype"}
        if ctx in gravish:
            c = (analysis.get("contexts") or {}).get(ctx) or {}
            if c.get("effective") or c.get("improves"):
                roles.add("revive_utility")
    if ctx == "S0_lone" or ctx == "S1_filler":
        hand_ctxs = ("S0_lone", "S1_filler", "S2_field_body",
                     "S_post_starter", "S_extra_field")
        ctxs = analysis.get("contexts") or {}
        hand_eff = any((ctxs.get(x) or {}).get("improves") for x in hand_ctxs)
        if not hand_eff and not (roles & {
                "starter_direct", "starter_indirect", "starter_pseudo",
                "starter_conditional", "starter_extender", "extender_pre",
                "extender_post", "extender_any"}):
            roles.add("hand_brick")
    return roles


def has_role(roles, cat):
    if cat == "starter_any":
        return any(x.startswith("starter_") for x in roles)
    if cat == "extender_any":
        return ("extender_any" in roles) or any(
            x in roles for x in ("extender_pre", "extender_post"))
    return cat in roles


def confusion(rows, role):
    tp = fp = fn = tn = 0
    for row in rows:
        if role not in row["_cats"]:
            continue
        pred = has_role(row["roles"], role)
        actual = role in row["expected_present"]
        if pred and actual:
            tp += 1
        elif pred and not actual:
            fp += 1
        elif not pred and actual:
            fn += 1
        else:
            tn += 1
    n = tp + fp + fn + tn
    prec = tp / (tp + fp) if (tp + fp) else None
    rec = tp / (tp + fn) if (tp + fn) else None
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "n": n,
            "precision": round(prec, 4) if prec is not None else None,
            "recall": round(rec, 4) if rec is not None else None}


def all_role_metrics(rows):
    cats = sorted({c for row in rows for c in row["_cats"]})
    return {c: confusion(rows, c) for c in cats if confusion(rows, c)["n"]}
