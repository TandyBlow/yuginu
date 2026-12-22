"""Generate search targets generically from deck/extra/effect semantics."""
from collections import Counter, defaultdict

from .core import TYPE_MONSTER, TYPE_SYNCHRO, TYPE_TUNER, card_name
from .semantics import SemanticIndex, card_matches_filter
from .symbolic_planner import required_codes


def _unique(lst):
    out = []
    for x in lst:
        if x not in out:
            out.append(x)
    return out


def _is_monster(fact):
    return int((fact.get("db") or {}).get("type", 0)) & TYPE_MONSTER


def _tuner(fact):
    return int((fact.get("db") or {}).get("type", 0)) & TYPE_TUNER


def _level(fact):
    return int((fact.get("db") or {}).get("level", 0))


def _synchro(fact):
    return int((fact.get("db") or {}).get("type", 0)) & TYPE_SYNCHRO


def _material_combos(extra_code, facts, pool_codes):
    fact = facts[extra_code]
    proc = fact.get("procedure") or {}
    if proc.get("method") != "synchro":
        return {"method": proc.get("method"), "combos": []}
    lv = _level(fact)
    tuners = [c for c in pool_codes if _is_monster(facts[c]) and _tuner(facts[c])]
    non_tuners = [c for c in pool_codes if _is_monster(facts[c])]
    if proc.get("non_tuner") == "synchro":
        non_tuners = [c for c in non_tuners if _synchro(facts[c])]
    modifiers = []
    for c in pool_codes:
        for lc in facts[c].get("level_changes", ()):
            if lc.get("delta"):
                modifiers.append({"code": c, "delta": int(lc["delta"]),
                                  "target_seq": lc.get("target_seq")})
    combos = []
    for t in tuners:
        for n in non_tuners:
            if t == n:
                continue
            base = _level(facts[t]) + _level(facts[n])
            if base == lv:
                combos.append({"tuner": t, "non_tuner": n,
                               "materials": [t, n], "level_change": None,
                               "sum": base})
            for m in modifiers:
                if m["code"] not in (t, n) or m["target_seq"] is None:
                    continue
                if base + m["delta"] == lv:
                    combos.append({"tuner": t, "non_tuner": n,
                                   "materials": [t, n],
                                   "level_change": m, "sum": base + m["delta"]})
    combos.sort(key=lambda x: (x["level_change"] is not None,
                               len(x["materials"]), x["materials"]))
    return {"method": "synchro", "target_level": lv, "combos": combos}


def _effect_graph(facts, codes):
    edges = []
    for actor in codes:
        fact = facts[actor]
        for e in fact.get("effects", ()):
            sel = e.get("selection")
            if not sel:
                continue
            acts = e.get("actions") or []
            if not any(a in acts for a in ("special_summon", "place_zone",
                                           "to_hand", "search")):
                continue
            targets = [c for c in codes if c != actor and
                       card_matches_filter(facts[c], sel.get("filter") or {},
                                           exclude_code=actor)]
            if targets:
                edges.append({"producer": actor,
                              "actions": sorted(set(acts)),
                              "kind": e.get("kind"),
                              "consumers": _unique(targets)})
    return edges


def generate_auto_targets(spec, index=None, cards=None, max_pairs=12):
    index = index or SemanticIndex()
    cards = cards or index.cards
    codes = _unique(list(spec.get("hand", ())) + list(spec.get("deck", ())) +
                    list(spec.get("extra", ())))
    facts = index.load_all(codes)
    forbidden = {int(x) for x in spec.get("forbidden", ())}
    main_codes = [c for c in _unique(list(spec.get("hand", ())) +
                                     list(spec.get("deck", ())))
                  if c not in forbidden]
    extra_codes = _unique(list(spec.get("extra", ())))
    extra_targets = []
    for code in extra_codes:
        fact = facts[code]
        if not _is_monster(fact):
            continue
        mc = _material_combos(code, facts, _unique(main_codes + extra_codes))
        extra_targets.append({
            "kind": "extra_reachability", "code": code,
            "name": card_name(cards, code),
            "level": _level(fact), "method": mc["method"],
            "reachable": bool(mc["combos"]),
            "combos": mc["combos"][:8],
            "requires_level_change": any(x["level_change"] for x in mc["combos"]),
        })
    reachable = [t for t in extra_targets if t["reachable"]]
    pairs = []
    for i, a in enumerate(reachable):
        for b in reachable[i + 1:]:
            ma = {m for c in a["combos"] for m in c["materials"]}
            mb = {m for c in b["combos"] for m in c["materials"]}
            overlap = sorted(ma & mb)
            pairs.append({
                "kind": "two_extra_monsters", "codes": [a["code"], b["code"]],
                "names": [a["name"], b["name"]],
                "shared_materials": overlap,
                "material_competition": len(overlap),
                "same_tuner": bool(
                    {c["tuner"] for c in a["combos"]} &
                    {c["tuner"] for c in b["combos"]}),
                "compatible_without_level_change": bool(
                    any(not c["level_change"] for c in a["combos"]) and
                    any(not c["level_change"] for c in b["combos"])),
            })
    pairs.sort(key=lambda p: (p["material_competition"],
                              not p["same_tuner"],
                              not p["compatible_without_level_change"],
                              p["codes"]))
    mat_use = defaultdict(list)
    for t in reachable:
        for c in t["combos"]:
            for m in c["materials"]:
                if t["code"] not in mat_use[m]:
                    mat_use[m].append(t["code"])
    competition = [{"code": c, "count": len(v), "extra_targets": v}
                   for c, v in sorted(mat_use.items()) if len(v) > 1]
    edges = _effect_graph(facts, _unique(main_codes + extra_codes + [t["code"] for t in reachable]))
    edge_map = {(e["producer"], c): e for e in edges for c in e["consumers"]}
    mutual = []
    for (a, b), e1 in sorted(edge_map.items()):
        if a != b and (b, a) in edge_map and a < b:
            mutual.append({"a": a, "b": b,
                           "a_actions": e1["actions"],
                           "b_actions": edge_map[(b, a)]["actions"]})
    self_special_cards = [
        {"code": c, "center_only": bool((facts[c].get("self_special") or {}).get("center_only")),
         "zone_mask": (facts[c].get("self_special") or {}).get("zone_mask")}
        for c in codes if facts[c].get("self_special")]
    initial_resources = {
        "hand": list(spec.get("hand", ())),
        "deck_counts": dict(Counter(spec.get("deck", ()))),
        "extra_counts": dict(Counter(spec.get("extra", ()))),
        "normal_summon_available": True,
        "self_special": self_special_cards,
        "one_shot_effect_count": sum(
            1 for c in codes for e in facts[c].get("effects", ())
            if e.get("count_limit") is not None),
    }
    subgoals = [{"field": [t["code"]], "source": "auto_extra_reachability"}
                for t in reachable[:8]]
    for p in pairs[:max_pairs]:
        subgoals.append({"field": list(p["codes"]),
                         "source": "auto_two_extra_monsters"})
    out = {
        "schema": "r7_auto_targets_v1",
        "note": "generated only from deck/extra cards, effects, levels and types",
        "extra_targets": extra_targets,
        "reachable_extras": [t["code"] for t in reachable],
        "pairs": pairs[:max_pairs],
        "material_competition": competition,
        "effect_graph_edges": edges,
        "mutual_resource_support": mutual,
        "initial_resources": initial_resources,
        "subgoals": subgoals,
    }
    return out


def goal_predicate(spec, subgoal):
    return {"field": list(subgoal.get("field", ())),
            "faceup_szone": list(subgoal.get("faceup_szone", ())),
            "hand": list(subgoal.get("hand", ()))}
