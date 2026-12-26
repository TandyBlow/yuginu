"""P11 C-G: single/pseudo/2-card/3-card/extra-deck comparison searches."""
from experiments.circular_v2.r251 import cards as C

from . import capabilities as CAP, engine_verify as EV, search as S, state as ST


def _brief(pool, r):
    return {"route_id": r["route_id"], "route_class": r["route_class"],
            "yield_tier": r["yield"]["tier"],
            "yield_reasons": r["yield"].get("reasons"),
            "depth": r["depth"], "core_relevance": r["core_relevance"],
            "opening_requirements": r["opening_requirements"],
            "deck_req": r["deck_req"], "extra_req": r["extra_req"],
            "final_zones": r["final_zones"],
            "narration": r.get("narration"),
            "steps": r.get("steps")}


def _verify_top(pool, routes, n=1):
    out = []
    for r in routes[:n]:
        v = EV.verify_route(pool, r)
        out.append({"route_id": r["route_id"], "ok": bool(v["ok"]),
                    "filler_independent": v.get("filler_independent"),
                    "attempts": v.get("attempts")})
    return out


def single_card(pool, target):
    res = S.run_search(pool, target, opts={
        "max_opening": 1, "allow_new_slots": False,
        "allow_generic_slots": False, "allow_extra": True},
        beam=25, max_depth=7, time_limit=12)
    return {"experiment": "C_single_card", "n_routes": res["n_routes"],
            "stats": res["stats"], "routes": [_brief(pool, r)
                                              for r in res["routes"][:10]],
            "verified": _verify_top(pool, res["routes"], 3)}


def pseudo_one(pool, target, filter=None):
    res = S.run_search(pool, target, opts={
        "max_opening": 2, "allow_new_slots": True,
        "allow_generic_slots": True, "allow_extra": True,
        "strict_symbolic_match": True},
        beam=40, max_depth=10, time_limit=15,
        extra_generic=[filter or {}] if filter is not None else ())
    routes = [r for r in res["routes"]
              if r["route_class"].startswith("pseudo_1card")]
    if not routes:
        routes = res["routes"][:10]
    return {"experiment": "D_pseudo_one",
            "filter": filter or {}, "n_total_routes": res["n_routes"],
            "n_pseudo_routes": sum(1 for r in res["routes"]
                                   if r["route_class"].startswith(
                                       "pseudo_1card")),
            "stats": res["stats"],
            "routes": [_brief(pool, r) for r in routes[:8]],
            "verified": _verify_top(pool, routes, 6)}


def typed_variants(pool, target, filters):
    out = []
    for key, flt in filters.items():
        res = S.run_search(pool, target, opts={
            "max_opening": 2, "allow_new_slots": True,
            "allow_generic_slots": True,
            "strict_symbolic_match": True}, beam=40, max_depth=10,
            time_limit=15, extra_generic=[flt] if flt is not None else ())
        routes = res["routes"]
        out.append({
            "variant": key, "filter": flt or {},
            "n_routes": res["n_routes"],
            "route_classes": sorted({r["route_class"] for r in routes}),
            "top": _brief(pool, routes[0]) if routes else None,
            "verified": _verify_top(pool, routes, 6)})
    return {"experiment": "D_typed_variants", "variants": out}

from .exp_pairs import (_second_info, _searched_card, _single_state_yield,
                        _swap_first_two, pair_analysis)


def extra_compare(pool, target):
    base_opts = {"max_opening": 2}
    off = S.run_search(pool, target, opts=dict(base_opts, allow_extra=False),
                       beam=35, max_depth=9, time_limit=12)
    on = S.run_search(pool, target, opts=dict(base_opts, allow_extra=True),
                      beam=35, max_depth=9, time_limit=12)
    return {
        "experiment": "G_extra",
        "extra_disallowed": {
            "n_routes": off["n_routes"], "max_tier": max(
                [r["yield"]["tier"] for r in off["routes"]] or [0]),
            "top": _brief(pool, off["routes"][0]) if off["routes"] else None,
            "stats": off["stats"]},
        "extra_allowed": {
            "n_routes": on["n_routes"], "max_tier": max(
                [r["yield"]["tier"] for r in on["routes"]] or [0]),
            "top": _brief(pool, on["routes"][0]) if on["routes"] else None,
            "extra_cards": sorted({c for r in on["routes"]
                                   for c in (r.get("extra_req") or {})}),
            "verified": _verify_top(pool, on["routes"], 24),
            "stats": on["stats"]},
        "extra_route_gain": on["n_routes"] - off["n_routes"],
    }


def multi_card(pool, target, time_limit=18):
    res = S.run_search(pool, target, opts={
        "max_opening": 3, "allow_new_slots": True,
        "allow_generic_slots": True, "allow_extra": True},
        beam=45, max_depth=10, time_limit=time_limit)
    sel = [r for r in res["routes"]
           if len(r.get("opening_requirements") or []) >= 3]
    return {"experiment": "F_multi_card", "n_total_routes": res["n_routes"],
            "n_multi_routes": len(sel), "stats": res["stats"],
            "routes": [_brief(pool, r) for r in sel[:8]],
            "verified": _verify_top(pool, sel, 5),
            "note": "opening_requirements>=3 的路线才计入 3+ 组件组合"}
