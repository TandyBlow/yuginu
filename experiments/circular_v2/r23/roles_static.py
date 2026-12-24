"""Static evidence role builders for R23 analyze_card."""
from .roles_helpers import _add


def static_roles(roles, static, sem, ident, contexts, prov_base):
    if static["plus_earner"]:
        eids = {e["eid"] for e in static["plus_earner"]}
        observed = any(
            step.get("cid") == ident.get("code") and step.get("eid") in eids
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
