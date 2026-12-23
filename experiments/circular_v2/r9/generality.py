"""斩机 generality check using the same route/probability extractor."""
import glob
import json
import math
import time
from collections import Counter
from pathlib import Path

from ..r8 import core
from ..r8.semantics import SemanticSource
from . import probability
from .generality_helpers import (CARDS, _available, _conditional, _draw_prob,
                                 _routes)

OUT = Path(__file__).resolve().parent.parent / "r9_results" / "generality"
def run(out_dir=None):
    out_dir = Path(out_dir or OUT)
    out_dir.mkdir(parents=True, exist_ok=True)
    cards = core.load_cards()
    orig = core.load_r6_deck(core.MATH_ORIG)
    deck = Counter(int(x) for x in orig["main"])
    extra = [int(x) for x in orig["extra"]]
    routes = _routes()
    route_summary = []
    for r in routes:
        route_summary.append({
            "goal": r.get("goal_name"), "route_id": r.get("route_id"),
            "hand_min": r["hand_min"], "deck_min": r["deck_min"],
            "extra_min": r["extra_min"],
            "extra_available": _available(r, extra),
            "generic": len(r["generic"]),
            "runtime": r.get("runtime_required"),
        })
    avail_routes = [r for r in routes if _available(r, extra)]
    draw_table = {}
    for c, label in CARDS.items():
        draw_table[str(c)] = {
            "name": label, "deck_count": int(deck.get(c, 0)),
            "draw_prob_by_count": {
                str(k): _draw_prob(sum(deck.values()), k)
                for k in (3, 2, 1, 0)}}
    base_any = probability.coverage(avail_routes, deck)
    # Extra-deck dependence: drop each required extra card in turn.
    extra_dep = {}
    for e in sorted({int(k) for r in routes for k in r["extra_min"]}):
        drop = [r for r in avail_routes if int(e) not in
                {int(k) for k in r["extra_min"]}]
        extra_dep[str(e)] = {
            "required_by_routes": sum(1 for r in routes if int(e) in
                                      {int(k) for k in r["extra_min"]}),
            "available_in_original": int(e) in set(extra),
            "coverage_without_extra_percent":
                probability.coverage(drop, deck)["percent"]}
    # Count sweep for the four queried cards (same deck composition, inert
    # placeholder keeps 40 cards when reducing; increasing gives larger deck).
    count_sweep = {}
    for c in CARDS:
        cur = int(deck.get(c, 0))
        rows = {}
        for k in (3, 2, 1, 0):
            d = Counter(deck)
            if k < cur:
                d[c] = k
                if k == 0:
                    d.pop(c, None)
                d[999999999] += cur - k
            elif k > cur:
                d[c] = k
            rows[str(k)] = {
                "deck_size": sum(d.values()),
                "coverage_any_extra_percent":
                    probability.coverage(avail_routes, d)["percent"],
                "draw_prob": _draw_prob(sum(d.values()), k),
            }
        count_sweep[str(c)] = rows
    # Conditional in-hand vs not-in-hand for all queried cards.
    cond = _conditional(avail_routes, deck, list(CARDS))
    set_route = [r for r in routes if r.get("goal_name") == "set_87804365"]
    set_cov = probability.coverage(set_route, deck) if set_route else None
    set_cond = _conditional(set_route, deck, [87804365]) if set_route else None
    direct_set = {
        "route_id": "direct_set_87804365_engine_probe",
        "goal_name": "set_87804365", "hand_min": {87804365: 1},
        "deck_min": {}, "extra_min": {}, "generic": [],
        "runtime_required": [], "impossible": False,
        "source": {"verification": "r9 solver probe strict 87804365 -> "
                                  "engine_verified 1 step"},
    }
    set_union = list(set_route) + [direct_set]
    set_union_cov = probability.coverage(set_union, deck)
    set_union_cond = _conditional(set_union, deck, [87804365])
    facts_missing = []
    src = SemanticSource("raw_lua_only")
    spec = core.starter_spec(core.MATH_ORIG, 36521307)
    facts = src.load_all(core.semantic_scope(spec))
    for c, f in facts.items():
        if f.get("missing_source"):
            facts_missing.append(int(c))
    src.close()
    out = {
        "schema": "r9_generality_v1",
        "deck": core.MATH_ORIG, "deck_size": sum(deck.values()),
        "routes": route_summary,
        "available_route_count": len(avail_routes),
        "unavailable_route_count": len(routes) - len(avail_routes),
        "draw_probabilities": draw_table,
        "coverage_any_extra": base_any,
        "conditional_in_hand": cond,
        "count_sweep": count_sweep,
        "extra_dependence": extra_dep,
        "set_87804365_route_count": len(set_route),
        "set_87804365_coverage": set_cov,
        "set_87804365_conditional": set_cond,
        "set_87804365_direct_set_alternative": {
            "route": direct_set, "union_route_count": len(set_union),
            "union_coverage": set_union_cov,
            "union_conditional": set_union_cond,
        },
        "missing_source_codes": sorted(facts_missing),
        "known_r8_outcomes": {"verified": 13, "unsupported_fusion": 92422871,
                              "search_budget": 16926971},
        "missing_semantics": [
            "92422871 fusion procedure not supported by abstract model",
            "16926971 search budget exhausted",
            "no series-specific scoring; same constraints/probability module",
        ],
    }
    path = out_dir / "generality.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                    encoding="utf-8")
    return out, path


if __name__ == "__main__":
    res, p = run()
    print(json.dumps({"path": str(p), "routes": len(res["routes"]),
                      "avail": res["available_route_count"],
                      "any_extra": res["coverage_any_extra"]["percent"]}))
