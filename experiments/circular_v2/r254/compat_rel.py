"""Directional pairwise compatibility evidence."""
from experiments.circular_v2.r253 import filters as FL
from . import profile_rules as R

RELATIONS = [
    "resource_conversion", "identity_synergy", "slot_sharing",
    "cost_synergy", "normal_summon_competition", "lock_conflicts",
    "resource_competition", "resilience_complement", "joint_gain",
    "external_resource_requirements",
]

_COMPLEMENT = {
    "protection": {"field_body", "starter", "extender"},
    "negate": {"starter", "extender", "field_body"},
    "removal": {"lock", "negate", "protection"},
    "grave_setup": {"revive", "grave_resource"},
    "search": {"starter", "extender", "entry"},
    "attribute_key": {"reveal_consumer", "protection", "removal"},
}

def _dir_relations(fa, fb, graph, profiles):
    ev = {k: [] for k in RELATIONS}
    rels = graph["relations"]
    # 1 resource conversion / 4 cost synergy / 10 external requirements
    for r in rels:
        if r["provider"] in fa["core"] and r["consumer"] in fb["core"] \
                and r["type"] != "lock_conflict":
            if r["type"] in ("reveal_condition",):
                ev["identity_synergy"].append(
                    {"provider": r["provider"], "consumer": r["consumer"],
                     "type": r["type"], "via": r["via_effect"]})
            elif r["type"] == "pay_cost":
                ev["cost_synergy"].append(
                    {"provider": r["provider"], "consumer": r["consumer"],
                     "via": r["via_effect"]})
            else:
                ev["resource_conversion"].append(
                    {"provider": r["provider"], "consumer": r["consumer"],
                     "type": r["type"], "via": r["via_effect"]})
    # 2 identity synergy: B needs reveal attr provided by A attributes
    for tok in sorted(fb["reveal_attrs"]):
        attr = tok.replace("ATTRIBUTE_", "")
        hits = sorted(c for c in fa["provided"]
                      if profiles[c].get("attr_name") == attr)
        if hits:
            ev["identity_synergy"].append(
                {"attr": tok, "provider_cards": hits})
    # 10 external requirements of A satisfied by B attrs/cards
    for c, n in fa["needs"]:
        if n["kind"] != "reveal":
            continue
        for tok in R.attr_names(n["filter"]):
            attr = tok.replace("ATTRIBUTE_", "")
            hits = sorted(x for x in fb["provided"]
                          if profiles[x].get("attr_name") == attr)
            if hits:
                ev["external_resource_requirements"].append(
                    {"consumer": c, "eid": n["eid"], "attr": tok,
                     "provider_cards": hits})
    # 3 slot sharing
    shared = sorted(fa["cards"] & fb["cards"])
    if shared:
        ev["slot_sharing"].append({"shared_cards": shared})
    # 5 normal summon competition
    if fa["normal_cards"] and fb["normal_cards"]:
        ev["normal_summon_competition"].append(
            {"a_cards": sorted(fa["normal_cards"]),
             "b_cards": sorted(fb["normal_cards"]),
             "note": "both contain normal-summonable main monsters without "
                     "self-special; heuristic"})
    # 6 lock conflicts: A lock forbids B extra targets
    for lk in fa["locks"]:
        for t in fb["extra_targets"]:
            ok, bad = FL.target_allows_locks(t, [lk])
            if not ok:
                ev["lock_conflicts"].append(
                    {"lock_card": lk.get("card"), "scope": lk.get("scope"),
                     "forbidden_target": t,
                     "allowed_races": lk.get("allowed_races"),
                     "allowed_types": lk.get("allowed_types"),
                     "allowed_setcards": lk.get("allowed_setcards")})
    # 7 resource competition: shared consumed targets or reveal attrs
    shared_targets = sorted(fa["consumed"] & fb["consumed"])
    for t in shared_targets:
        ev["resource_competition"].append(
            {"kind": "shared_target", "target": t})
    shared_attrs = sorted(fa["reveal_attrs"] & fb["reveal_attrs"])
    for tok in shared_attrs:
        ev["resource_competition"].append(
            {"kind": "shared_hand_attribute", "attr": tok})
    # 8 resilience complement
    for x in sorted(fa["outs"]):
        for y in sorted(fb["outs"]):
            if y in _COMPLEMENT.get(x, set()):
                ev["resilience_complement"].append({"a_output": x,
                                                    "b_output": y})
    # 9 joint gain: hyperedge inputs span both axes (materials) or B target
    for h in graph["hyperedges"]:
        req = h.get("requirement") or {}
        if h["kind"] == "extra_material":
            hit = None
            for cb in req.get("combinations") or ():
                ca = sorted(set(cb) & fa["core"])
                cbk = sorted(set(cb) & fb["core"])
                if ca and cbk:
                    hit = (ca, cbk)
                    break
            if hit:
                ev["joint_gain"].append(
                    {"hyperedge": h["kind"], "target": h.get("target"),
                     "a_inputs": hit[0], "b_inputs": hit[1]})
        elif h["kind"] == "reveal_multi_attribute":
            per_attr = req.get("per_attr") or {}
            target = h.get("target")
            if target in fb["core"]:
                sa = sorted(attr for attr, cs in per_attr.items()
                            if set(cs) & fa["provided"])
                sb = sorted(attr for attr, cs in per_attr.items()
                            if set(cs) & fb["provided"])
                if sa and sb and set(sa) != set(sb):
                    ev["joint_gain"].append(
                        {"hyperedge": h["kind"], "target": target,
                         "a_attrs": sa, "b_attrs": sb})
    for k, v in ev.items():
        if k == "joint_gain":
            seen, uniq = set(), []
            for item in v:
                key = (item.get("hyperedge"), item.get("target"),
                       tuple(item.get("a_inputs") or item.get("a_attrs") or ()),
                       tuple(item.get("b_inputs") or item.get("b_attrs") or ()))
                if key not in seen:
                    seen.add(key)
                    uniq.append(item)
            ev[k] = uniq
    return ev
