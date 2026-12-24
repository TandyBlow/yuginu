"""Context planning and top-level analyze_card orchestrator."""
from experiments.circular_v2.r23 import identity as ID

from . import patches
from . import static_roles as SR
from .role_context import ROLE_ORDER, run_context
from .role_decide import (extender_decision, starter_decision, static_decision)
from .role_partners import _auto_partners
from .role_virtual import (_hand_supply_partner, _simple_mzone_filter,
                           _virtual_body_from_filter)


def _run_contexts(cid, deck, info, partners, field_partner, depth, budget,
                  choice_cap, names_override=None):
    if names_override is not None:
        names = list(names_override)
    else:
        names = ["S0_lone", "S1_filler", "S2_field_body", "S_post_starter"]
        if info["grave_usable"] or info.get("has_revive"):
            names.append("S4_grave_self")
        if info.get("has_revive") and field_partner is not None and partners:
            gp = next((c for c in partners if c != field_partner), None)
            if gp is not None:
                names.append("S_field_grave_partner")
        if ID.identity(cid)["flags"].get("trap"):
            names.append("S5_trap_set")
        if info.get("has_revive"):
            names.append("S_grave_target")
        if ID.identity(cid)["flags"].get("extra_deck") or \
                info.get("has_self_ss") or "不能通常召唤" in (
                    info["identity"].get("desc") or ""):
            names.append("S_extra_field")
        if partners:
            names += ["S1_partner", "S_field_vs_reveal", "S_gy_target_l2",
                      "S_gy_target_archetype", "S_removed_archetype"]
        if info.get("is_extra") and partners:
            mats = (patches._semantics(cid).get("materials") or {})
            has_norm = any("normal_monster" in (p.get("patterns") or [])
                           for p in mats.get("parts") or [])
            if has_norm:
                names.append("S_field_hand_partner")
    seen_names = []
    for n in names:
        if n not in seen_names:
            seen_names.append(n)
    results = {}
    for n in seen_names:
        if n in ("S2_field_body", "S_post_starter", "S5_trap_set"):
            p = field_partner
        elif n == "S_field_vs_reveal" and field_partner is not None:
            p = field_partner
        elif n == "S_field_grave_partner":
            gp = next((c for c in partners if c != field_partner), None)
            p = (field_partner, gp) if gp is not None else field_partner
        elif n == "S_field_hand_partner":
            p = _hand_supply_partner(cid, partners)
        elif partners and n not in (
                "S0_lone", "S1_filler", "S4_grave_self", "S5_trap_set",
                "S_extra_field", "S_grave_target"):
            p = partners[0]
        else:
            p = None
        try:
            results[n] = run_context(n, cid, deck, partner=p, depth=depth,
                                     budget=budget, choice_cap=choice_cap)
        except Exception as e:
            results[n] = {"context": n, "error": str(e), "effective": False,
                          "improves": False, "nodes": 0}
    return results


def analyze_card(cid, deck, partner=None, depth=4, budget=180,
                 choice_cap=2, contexts=None, partners=None,
                 field_partner=None):
    cid = int(cid)
    patches.install()
    info = SR.static_info(cid, deck)
    auto_p, auto_field = _auto_partners(cid, deck, info)
    if partner is None and partners is None:
        partners = auto_p
    partners = list(partners or ([] if partner is None else [partner]))
    if field_partner is None:
        vf = _simple_mzone_filter(cid)
        if vf is not None:
            field_partner = _virtual_body_from_filter(vf)
        elif auto_field is not None:
            field_partner = auto_field
        elif info.get("is_extra") and info.get(
                "extra_material_candidates"):
            field_partner = info["extra_material_candidates"][0]
    results = _run_contexts(cid, deck, info, partners, field_partner,
                            depth, budget, choice_cap,
                            names_override=contexts)
    roles = set()
    evidence = {}
    notes = []

    def add(role, why):
        roles.add(role)
        evidence.setdefault(role, []).append(why)

    starter_ev, cond_ctx = starter_decision(cid, deck, info, results, add)
    extender_decision(cid, deck, results, roles, info, add, starter_ev,
                      cond_ctx)
    static_decision(cid, deck, info, results, roles, add)
    ordered = [r for r in ROLE_ORDER if r in roles]
    return {
        "cid": cid, "name": info["name"], "roles": ordered,
        "evidence": evidence, "contexts": results,
        "static": {k: info[k] for k in (
            "semantic_status", "v2_present", "effects", "unmodeled",
            "hopt_keys", "triggers", "supply_kinds", "demand_kinds",
            "called_by", "deck_target", "extra_material_for",
            "material_for_extra", "grave_usable", "hand_usable",
            "normal_summonable", "requires_tribute",
            "cannot_normal_summon", "is_extra", "is_vanilla",
            "has_search", "has_send", "has_draw", "has_self_ss",
            "has_tokens", "has_extra_normal", "has_interaction",
            "has_support", "has_terminal", "has_revive",
            "extra_summon_effect", "has_deck_ss", "search_terminal")},
        "notes": notes,
    }
