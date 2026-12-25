"""Axis fact extraction for compatibility relations."""
from experiments.circular_v2.r253 import filters as FL
from . import profile_rules as R

def _core_cards(a):
    m = a.get("meta") or {}
    kind = m.get("kind")
    cards = set(a["cards"])
    if kind == "conditional_chain":
        return {int(m["enabler"])} | {int(t) for t in m.get("targets") or ()}
    if kind == "search_entry_chain":
        return {int(m["searcher"])} | {int(t) for t in m.get("targets") or ()}
    if kind == "attribute_reveal_network":
        return {int(c) for c in m.get("consumers") or ()}
    if kind == "extra_material_hyperedge":
        return {int(m["target"])} | {
            int(c) for c in m.get("essential_materials") or ()}
    return cards


def _axis_facts(axes, profiles, graph):
    facts = {}
    rels = graph["relations"]
    for a in axes:
        cards = set(a["cards"])
        core = _core_cards(a)
        m = a.get("meta") or {}
        kind = m.get("kind")
        attrs = {profiles[c].get("attr_name") for c in cards
                 if profiles[c].get("attr_name")}
        outs = set((a.get("outputs") or {}).get("realized") or ())
        outs_c = set((a.get("outputs") or {}).get("conditional") or ())
        needs = [(c, n) for c in core for n in profiles[c].get("needs") or ()]
        reveal_attrs = {t for _c, n in needs if n["kind"] == "reveal"
                        for t in R.attr_names(n["filter"])}
        pay_filters = [(c, n) for c, n in needs if n["kind"] == "pay_cost"]
        require_filters = [(c, n) for c, n in needs
                           if n["kind"] in ("require", "target")]
        extra_targets = [c for c in cards if profiles[c]["flags"].get(
            "is_extra")]
        locks = [lk for c in cards for lk in FL.extra_locks(c)]
        consumed, supplied_targets = set(), set()
        for r in rels:
            if r["type"] == "lock_conflict":
                continue
            if r["provider"] in core and r["consumer"] in core and r["type"] in (
                    "search", "special_summon_deck", "special_summon_extra",
                    "special_summon_grave", "special_summon_hand", "revive",
                    "send_to_grave"):
                consumed.add(r["consumer"])
            if r["provider"] in core:
                supplied_targets.add(r["consumer"])
        normal_cards = [c for c in core if profiles[c]["flags"].get(
            "normal_summonable") and not profiles[c]["flags"].get(
            "self_special") and c not in extra_targets]
        facts[a["id"]] = {
            "cards": cards, "core": core,
            "provided": set(m.get("providers") or ()) if kind ==
            "attribute_reveal_network" else core,
            "attrs": attrs, "outs": outs | outs_c,
            "realized": outs, "conditional": outs_c, "needs": needs,
            "reveal_attrs": reveal_attrs, "pay_filters": pay_filters,
            "require_filters": require_filters, "extra_targets": extra_targets,
            "locks": locks, "consumed": consumed,
            "supplied_targets": supplied_targets, "normal_cards": normal_cards,
        }
    return facts
