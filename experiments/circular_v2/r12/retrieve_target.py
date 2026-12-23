"""Target-card tactic discovery: conjunctive requirements and route assembly."""
import time

from . import common
from .retrieve_engine import Retriever
from .retrieve_explain import explain_route
from .retrieve_route import _route_rank
from .retrieve_solve import solve_effect, effect_goals, _MAX_ROUTES
from . import retrieve_base as B

_ACTIVATED = {"activate", "ignition", "trigger_optional", "trigger_forced",
              "quick", "quick_forced"}
_SKIP_REQ = {"event_reason"}
_MAX_ROUTES = 120


def _rss_mb():
    try:
        import psutil
        return round(psutil.Process().memory_info().rss / 1048576.0, 1)
    except Exception:
        return None


def discover(card_id, depth=2, ret_kwargs=None, max_routes=_MAX_ROUTES,
             max_effects=None):
    t0 = time.perf_counter()
    ret = Retriever(**(ret_kwargs or {}))
    try:
        card = ret.card_json(card_id)
        meta = ret.meta(card_id)
        if not card:
            return {"card_id": card_id, "error": "no_v2_script",
                    "card_name": meta.get("name")}
        effects = []
        for eff in card.get("effects") or ():
            if eff.get("kind") in _ACTIVATED:
                effects.append(eff)
        if not effects:
            for eff in card.get("effects") or ():
                if eff.get("kind") not in ("continuous", "field", "single"):
                    effects.append(eff)
        if max_effects:
            effects = effects[:max_effects]
        effects_out, all_routes = [], []
        for eff in effects:
            routes, ginfo = solve_effect(ret, card_id, eff, depth, max_routes)
            all_routes.extend(routes)
            effects_out.append({
                "effect_id": eff.get("effect_id"),
                "kind": eff.get("kind"), "mandatory": eff.get("mandatory"),
                "span": eff.get("span"),
                "event_codes": eff.get("event_codes"),
                "requirements": [B.goal_brief(r) for r in
                                 effect_goals(eff)],
                "goal_info": [{"goal_key": gi["goal_key"],
                               "goal": gi["goal"],
                               "n_options": gi["n_options"],
                               "reason": gi["reason"],
                               "per_goal": gi.get("per_goal")}
                              for gi in ginfo],
                "n_routes": len(routes), "routes": routes,
            })
        for r in all_routes:
            r["explanation_zh"] = explain_route(r)
        all_routes.sort(key=_route_rank)
        cands = sorted(ret.candidates.values(),
                       key=lambda c: (c.get("kind", ""), c.get("card_id", 0),
                                      str(c.get("effect_id") or "")))
        elapsed = round(time.perf_counter() - t0, 3)
        return {
            "card_id": int(card_id), "card_name": meta.get("name"),
            "depth": depth,
            "meta": {"elapsed_sec": elapsed,
                     "rss_mb": _rss_mb(),
                     "expansions": ret.expansions,
                     "queries": ret.queries,
                     "budget_exhausted": ret.budget_exhausted,
                     "truncated": dict(ret.truncated),
                     "pruned_cycles": ret.pruned_cycles,
                     "incomplete": dict(ret.incomplete),
                     "n_candidates_raw": len(cands),
                     "extractor_version": "r12-v2-1"},
            "card_v2": {"path": card.get("path"),
                        "v2_status": card.get("v2_status"),
                        "v2_sha256": card.get("v2_sha256"),
                        "unexplained": card.get("unexplained"),
                        "rt_det": card.get("rt_det"),
                        "custom_events": card.get("custom_events")},
            "effects": effects_out,
            "routes": all_routes[:max_routes * 2],
            "n_routes_total": len(all_routes),
            "candidates": cands,
        }
    finally:
        ret.close()
