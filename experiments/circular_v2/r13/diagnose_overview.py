"""Frozen R12 overview and ablation row formatting for R13."""
from .diagnose_ablate import _route_cards
from .diagnose_trace import KNOWN


def frozen_overview(d):
    meta = d.get("meta") or {}
    cands, routes = d.get("candidates") or [], d.get("routes") or []
    hits, cand_counts, chosen = {str(c): 0 for c in KNOWN}, {}, {}
    for c in cands:
        cid = c.get("card_id")
        if cid in KNOWN:
            x = cand_counts.setdefault(str(cid), {"n": 0, "satisfied": 0, "kinds": {}})
            x["n"] += 1
            x["satisfied"] += int(bool(c.get("satisfied")))
            k = str(c.get("kind"))
            x["kinds"][k] = x["kinds"].get(k, 0) + 1
    for r in routes:
        ids = _route_cards(r)
        for c in KNOWN:
            if c in ids:
                hits[str(c)] += 1
        evq = next((q for q in r.get("requirements") or [] if str(q.get("goal_key") or "").startswith("event")), None)
        if evq:
            ch = evq.get("chosen") or {}
            pr, tr = ch.get("provider") or {}, ch.get("transform") or {}
            k = "%s:%s|%s:%s" % (pr.get("card_id"), pr.get("effect_id"), tr.get("card_id"), tr.get("effect_id"))
            z = chosen.setdefault(str(r.get("effect_id")), {})
            z[k] = z.get(k, 0) + 1
    ice_tf = [c for c in cands if c.get("card_id") == 79473793 and c.get("kind") == "transformed_provider" and (c.get("transform") or {}).get("card_id") == 31036355 and "EVENT_CHAIN_NEGATED" in str(c.get("goal_key"))]
    flags = {k: sum(1 for r in routes if (r.get("flags") or {}).get(k)) for k in ("E1_opportunity", "E2_own_proactive", "E3_no_opponent_deck_dep", "E4_no_opponent_choice", "E5_resource_or_turn_reduction")}
    return {
        "meta": meta, "n_candidates": len(cands), "n_routes": len(routes),
        "n_routes_total": d.get("n_routes_total"),
        "effects": [{"effect_id": e.get("effect_id"), "n_routes": e.get("n_routes"), "requirements": e.get("requirements")} for e in d.get("effects") or []],
        "truncated": meta.get("truncated"),
        "candidate_known_cards": cand_counts, "route_known_card_hits": hits,
        "chosen_event_providers": chosen, "route_flag_counts": flags,
        "ice_transformed_provider_via_force_candidates": len(ice_tf),
        "ice_transformed_provider_via_force_satisfied": sum(1 for c in ice_tf if c.get("satisfied")),
    }


def ablation_rows(ablations):
    rows = []
    for a in ablations:
        h = a["route_known_card_hits"]
        rows.append({
            "config": a["config"], "elapsed_sec": a["elapsed_sec"], "rss_mb": a["rss_mb"],
            "expansions": a["expansions"], "budget_exhausted": a["budget_exhausted"],
            "n_candidates": a["n_candidates"], "n_routes": a["n_routes"], "e3_routes": a["n_e3_routes"],
            "route_known_card_hits": h, "route_hit_79473793": h.get("79473793"),
            "route_hit_41420027": h.get("41420027"), "route_hit_31036355": h.get("31036355"),
            "route_hit_14087893": h.get("14087893"), "route_hit_29762407": h.get("29762407"),
            "truncated": a["truncated"], "chosen_event_providers": a["chosen_event_providers"],
        })
    return rows
