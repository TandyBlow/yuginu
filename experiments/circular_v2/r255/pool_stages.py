"""Candidate source mapping, semantic compile check and ordering."""
from collections import Counter, defaultdict

from experiments.circular_v2.r255 import semantics as SM

REL_OPS = {
    "send_to_grave": {"send_to_grave"},
    "special_summon_hand": {"summon_from_hand", "summon_self"},
    "special_summon_grave": {"revive", "summon_self"},
    "special_summon_deck": {"summon_deck"},
    "special_summon_removed": {"summon_self", "revive"},
    "special_summon": {"summon_deck", "revive", "summon_from_hand",
                       "summon_self"},
    "place_field": {"set_szone"},
    "target_demand": {"search", "send_to_grave", "summon_deck", "revive",
                      "summon_from_hand", "summon_self", "destroy",
                      "set_szone", "to_hand", "to_deck", "draw", "banish"},
    "pay_cost": set(),
    "reveal_condition": {"search", "summon_deck", "send_to_grave"},
    "demand_identity": {"search", "summon_deck", "send_to_grave"},
}


def source_of(cand):
    path = cand.get("path") or ""
    rel = cand.get("relation")
    if path == "A_hyperedge_materials":
        return "extra_material"
    if path == "A_resource_chain":
        return "multi_step_resource_conversion"
    if rel == "send_to_grave":
        return "grave_dump"
    if rel in ("special_summon_grave", "special_summon_removed"):
        return "revive"
    if rel in ("special_summon_hand", "special_summon_deck",
               "special_summon"):
        return "special_summon"
    if rel == "pay_cost":
        return "hand_cost"
    if rel in ("reveal_condition", "demand_identity"):
        return "identity_reveal"
    if rel == "place_field":
        return "set_place_field"
    if rel == "target_demand":
        po = (cand.get("provider_outputs") or {}).get("realized") or []
        cond = (cand.get("provider_outputs") or {}).get("conditional") or []
        tags = set(po) | set(cond)
        if "search" in tags:
            return "search"
        if "grave_setup" in tags or "send_to_grave" in tags:
            return "grave_dump"
        if "special_summon" in tags or "revive" in tags:
            return "special_summon"
        return "triggered_effect_relation"
    return "other_relation"


def _action_moves(card_actions):
    ops = set()
    for a in card_actions:
        for m in a.get("moves") or ():
            ops.add(m.get("op"))
    return ops


def _covers(cards, rel):
    need = REL_OPS.get(rel)
    if need is None:
        return bool(cards)
    if rel == "pay_cost":
        return any(a.get("costs") for c in cards for a in SM.card_actions(c))
    if rel in ("reveal_condition", "demand_identity"):
        return any(bool(SM.card_actions(c)) for c in cards)
    ops = set()
    for c in cards:
        ops |= _action_moves(SM.card_actions(c))
    return bool(ops & need)


def semantic_compile(cand):
    cards = [int(c) for c in cand.get("cards") or ()]
    acts = {c: SM.card_actions(c) for c in cards}
    if cand.get("path") == "A_hyperedge_materials":
        return {"supported": False, "reason": "extra_material_xys_solver_only",
                "cards_with_actions": sum(1 for c in cards if acts[c]),
                "n_actions": sum(len(acts[c]) for c in cards)}
    if cand.get("path") == "A_resource_chain":
        links = cand.get("relations") or []
        ok_links = []
        for l in links:
            p = int(l.get("provider"))
            x = int(l.get("consumer"))
            ok = _covers([p, x], l.get("type"))
            ok_links.append(ok)
        supported = bool(ok_links) and all(ok_links)
        return {"supported": supported,
                "reason": None if supported else "chain_link_unmapped",
                "links": ok_links,
                "cards_with_actions": sum(1 for c in cards if acts[c]),
                "n_actions": sum(len(acts[c]) for c in cards)}
    rel = cand.get("relation")
    p = cand.get("provider")
    c = cand.get("consumer")
    if p is not None and c is not None:
        cards2 = [int(p), int(c)]
        supported = _covers(cards2, rel)
        return {"supported": supported,
                "reason": None if supported else "relation_op_unmapped",
                "relation": rel,
                "provider_ops": sorted(_action_moves(acts[int(p)])),
                "consumer_ops": sorted(_action_moves(acts[int(c)])),
                "cards_with_actions": sum(1 for c2 in cards2 if acts[c2]),
                "n_actions": sum(len(acts[c2]) for c2 in cards2)}
    supported = _covers(cards, rel)
    return {"supported": supported,
            "reason": None if supported else "relation_op_unmapped",
            "relation": rel,
            "cards_with_actions": sum(1 for x in cards if acts[x]),
            "n_actions": sum(len(acts[x]) for x in cards)}


def compilable_req(cand, sem):
    """Concrete resource requirement exists after semantic support."""
    if not sem.get("supported"):
        return False
    cards = [int(c) for c in cand.get("cards") or ()]
    for c in cards:
        for a in SM.card_actions(c):
            if a.get("moves"):
                for m in a["moves"]:
                    f = m.get("filter") or {}
                    if m["op"] in ("summon_self", "revive") or \
                            any(v for v in f.values() if v is not None):
                        return True
            if a.get("costs") or a.get("reqs"):
                return True
    return False


def starter_card(cand):
    cards = [int(c) for c in cand.get("cards") or ()]
    p = cand.get("provider")
    if p is not None and int(p) in cards:
        return [int(p)]
    rels = cand.get("relations") or []
    if rels:
        p = rels[0].get("provider")
        if p is not None and int(p) in cards:
            return [int(p)]
    return cards[:1]


def order_candidates(cands, seed=255):
    """Deterministic interleave by source, preserving fixed randomness."""
    import random
    rng = random.Random(seed)
    groups = defaultdict(list)
    for i, c in enumerate(cands):
        groups[source_of(c)].append((i, c))
    for g in groups.values():
        rng.shuffle(g)
    keys = sorted(groups)
    out = []
    idx = {k: 0 for k in keys}
    while True:
        progressed = False
        for k in keys:
            g = groups[k]
            if idx[k] < len(g):
                out.append(g[idx[k]][1])
                idx[k] += 1
                progressed = True
        if not progressed:
            break
    return out


def source_counts(cands):
    return dict(Counter(source_of(c) for c in cands))
