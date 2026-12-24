"""Step-level resource helpers used by flow_sim.simulate."""
from collections import Counter

from . import extract_ops as EO
from . import resources as RS


def _assign_refs(i, role, concrete, ext_list, consumed_by_code,
                 material_covered, material_by_source, material_groups,
                 generic_items, generic_consumed, ext_refs_max):
    if role and (role.get("material_rule") or {}) and concrete:
        keys = []
        for c in concrete:
            zone = EO.loc_to_zone(c.get("location"))
            code = c["code"]
            if not zone or zone == "deck":
                continue
            keys.append((zone, code))
            material_covered.add((zone, code))
        if keys:
            mrule = role["material_rule"]
            src = str(mrule.get("source") or "unknown")
            g = material_by_source.get(src)
            if g is None:
                g = {"source": mrule.get("source"),
                     "material_rule": mrule, "covered": []}
                material_by_source[src] = g
                material_groups.append(g)
            g["covered"].extend(keys)
    elif role and ext_list:
        rem_cons = Counter(consumed_by_code)
        cons, prereq = [], []
        for zc in ext_list:
            if rem_cons[zc] > 0:
                rem_cons[zc] -= 1
                cons.append(zc)
                generic_consumed[zc] += 1
            else:
                prereq.append(zc)
        pats = list(role.get("patterns") or [])
        mrule = role.get("material_rule") or {}
        common = {"patterns": pats, "step": i,
                  "evidence": role.get("evidence") or {},
                  "material_rule": role.get("material_rule"),
                  "link_rating": mrule.get("link_rating"),
                  "same_level": bool(mrule.get("kind") ==
                                     "xyz_generic")}
        if cons:
            generic_items.append(dict(common, **{
                "kind": "generic_card", "zone": role.get("zone"),
                "location": role.get("location"),
                "count": len(cons), "consume": True,
            }))
        if prereq:
            generic_items.append(dict(common, **{
                "kind": "generic_card", "zone": role.get("zone"),
                "location": role.get("location"),
                "count": len(prereq), "consume": False,
            }))
    else:
        per_step = Counter(ext_list)
        for k, n in per_step.items():
            ext_refs_max[k] = max(ext_refs_max[k], n)


def _deck_and_actions(i, s, pre, post, viewer, deck_ref_codes,
                      pending_deck, deck_req, activations, effect_uses,
                      deck_random_count):
    db = RS.deck_count(pre, viewer)
    da = RS.deck_count(post, viewer)
    deck_delta = (db - da) if db is not None and da is not None else 0
    for code, n in deck_ref_codes.items():
        pending_deck[code] += n
    step_deck_specific = Counter()
    if deck_delta > 0:
        left = deck_delta
        for code in list(pending_deck.keys()):
            if left <= 0:
                break
            take = min(left, pending_deck[code])
            if take > 0:
                deck_req[code] += take
                step_deck_specific[code] += take
                pending_deck[code] -= take
                left -= take
            if pending_deck[code] <= 0:
                del pending_deck[code]
        if left > 0:
            deck_random_count += left
    op = s.get("op") or {}
    is_act = s.get("player") == viewer and (
        op.get("type") in ("activate", "chain") or
        (s.get("pt") == "SELECT_EFFECTYN" and op.get("type") == "yes"))
    if is_act:
        if op.get("code"):
            info = RS.effect_use_info(op, op.get("code"))
            act = {"code": op.get("code"), "desc": op.get("desc"),
                   "type": op.get("type"), "prompt": s.get("pt"),
                   "step": i, "hopt_name": bool(
                       info and info.get("hopt_name")),
                   "hopt_key": info.get("hopt_key") if info else None}
            activations.append(act)
            if info:
                effect_uses.append(info)
    return deck_random_count, step_deck_specific, deck_delta, op
