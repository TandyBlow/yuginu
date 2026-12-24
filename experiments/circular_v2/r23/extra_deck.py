"""Main + extra deck joint structure and counterfactual replacement impact."""
from collections import defaultdict

from . import decks as DK
from . import effect_parse as EP
from . import identity as ID
from . import materials as MAT
from . import roles as RL


def _uniq_cards(deck):
    return sorted(set(deck.get("main") or [])), sorted(set(deck.get("extra") or []))


def extra_structure(deck):
    main_c, extra_c = _uniq_cards(deck)
    specs = {ex: EP.card_semantics(ex).get("materials") for ex in extra_c}
    cands = {}
    for ex in extra_c:
        spec = specs.get(ex) or {}
        parts = spec.get("parts") or []
        per_part = []
        for p in parts:
            mem = [c for c in main_c if MAT.part_matches(ID.identity(c), p)]
            per_part.append({"raw": p.get("raw"), "count": p.get("count", 1),
                             "members": mem})
        combo = MAT.match_field(main_c, spec, limit=6) if parts else []
        # also allow extra deck pieces as material when parts mention them
        all_field = [c for c in main_c + extra_c if c != ex]
        combo_all = MAT.match_field(all_field, spec, limit=6) if parts else []
        only_main = [x for x in combo if all(main_c[i] == main_c[i] for i in x)]
        cands[ex] = {
            "name": ID.name(ex), "kind": spec.get("kind"),
            "text": spec.get("text"), "status": spec.get("status"),
            "per_part": per_part,
            "example_combos": [[main_c[i] for i in comb] for comb in only_main[:4]],
            "extra_piece_combos": [[all_field[i] for i in comb]
                                   for comb in combo_all[:4]
                                   if any(all_field[i] not in main_c for i in comb)],
            "support_main": bool(only_main),
        }
    overlap = []
    for i, a in enumerate(extra_c):
        for b in extra_c[i + 1:]:
            ma = {m for p in cands[a]["per_part"] for m in p["members"]}
            mb = {m for p in cands[b]["per_part"] for m in p["members"]}
            ov = sorted(ma & mb)
            if ov:
                overlap.append({"extras": [a, b],
                                "names": [ID.name(a), ID.name(b)],
                                "overlap": ov,
                                "overlap_names": [ID.name(x) for x in ov]})
    comp = defaultdict(list)
    for ex in extra_c:
        for p in cands[ex]["per_part"]:
            for m in p["members"]:
                comp[m].append(ex)
    complements = [{"main": m, "main_name": ID.name(m), "extras": exs,
                    "extra_names": [ID.name(x) for x in exs]}
                   for m, exs in sorted(comp.items()) if len(exs) > 1]
    return {"extras": cands, "overlap": overlap,
            "main_complements": complements}


def _affected_main(deck, roles_map, changed):
    main_c = sorted(set(deck.get("main") or []))
    out = []
    cs = set(changed)
    for c in main_c:
        r = (roles_map or {}).get(str(c)) or (roles_map or {}).get(c) or {}
        blob = str(r.get("roles") or {})
        hit = any(str(x) in blob for x in cs)
        if not hit:
            for ex in cs:
                spec = EP.card_semantics(ex).get("materials") or {}
                for p in spec.get("parts") or ():
                    if MAT.part_matches(ID.identity(c), p):
                        hit = True
                        break
                if hit:
                    break
        if not hit and r.get("roles"):
            ro = r.get("roles") or {}
            if any(k.startswith("starter") or k.startswith("extender")
                   for k in ro):
                hit = True
        if hit:
            out.append(c)
    return out[:20]


def _role_brief(r):
    return {k: v.get("status") for k, v in (r.get("roles") or {}).items()}


def extra_impact(deck, remove_cid=None, add_cid=None, roles_map=None,
                 depth=4, budget=260, choice_cap=4):
    base = {"main": list(deck.get("main") or []),
            "extra": list(deck.get("extra") or [])}
    variant = {"main": list(base["main"]), "extra": list(base["extra"])}
    if remove_cid is not None:
        variant["extra"] = [c for c in variant["extra"]
                            if int(c) != int(remove_cid)]
    if add_cid is not None and int(add_cid) not in variant["extra"]:
        variant["extra"].append(int(add_cid))
    changed = [c for c in (remove_cid, add_cid) if c is not None]
    affected = _affected_main(deck, roles_map, changed)
    deltas = []
    for c in affected:
        before = RL.analyze_card(c, deck=base, depth=depth, budget=budget,
                                 choice_cap=choice_cap)
        after = RL.analyze_card(c, deck=variant, depth=depth, budget=budget,
                                choice_cap=choice_cap)
        rb, ra = _role_brief(before), _role_brief(after)
        if rb != ra:
            deltas.append({
                "card": c, "name": ID.name(c),
                "removed_roles": {k: v for k, v in rb.items() if k not in ra},
                "added_roles": {k: v for k, v in ra.items() if k not in rb},
                "changed_status": {k: [rb[k], ra[k]] for k in rb
                                   if k in ra and rb[k] != ra[k]},
                "context_effective_before": {
                    k: v.get("effective") for k, v in
                    (before.get("contexts") or {}).items()},
                "context_effective_after": {
                    k: v.get("effective") for k, v in
                    (after.get("contexts") or {}).items()},
            })
    removed = int(remove_cid) if remove_cid is not None else None
    added = int(add_cid) if add_cid is not None else None
    structure_before = extra_structure(base)
    structure_after = extra_structure(variant)
    main_c = sorted(set(base.get("main") or []))
    return {
        "remove": removed, "remove_name": ID.name(removed) if removed else None,
        "add": added, "add_name": ID.name(added) if added else None,
        "affected_main_cards": affected,
        "role_deltas": deltas,
        "structure_before": {"extras": sorted(structure_before["extras"])},
        "structure_after": {"extras": sorted(structure_after["extras"])},
        "gained_material_links": {
            str(added): structure_after["extras"].get(added),
        } if added is not None else {},
        "lost_material_links": {
            str(removed): structure_before["extras"].get(removed),
        } if removed is not None else {},
        "variant_main_size": len(base["main"]),
        "note": "只重算受影响主卡组卡片；未改动卡片角色沿用基线。",
    }


def extra_roles(deck, depth=4, budget=260, choice_cap=4):
    out = {}
    for c in sorted(set(deck.get("extra") or [])):
        r = RL.analyze_card(c, deck=deck, depth=depth, budget=budget,
                            choice_cap=choice_cap)
        out[str(c)] = {"name": r.get("name"),
                       "roles": {k: v.get("status")
                                 for k, v in (r.get("roles") or {}).items()},
                       "starter": r.get("starter"),
                       "extender": r.get("extender")}
    return out
