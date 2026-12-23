"""Audit R9 counterfactual.py formulas and related probability/optimizer edges."""
import math

from experiments.circular_v2.r9 import counterfactual, library, probability

from audit_r9_common import DENOM, load_decks, load_json
from audit_r9_edges import bruteforce_check, cache_bug, denom_bug


def _feasible(route, h, deck, drop_dmin_card=None):
    hmin = {int(k): int(v) for k, v in (route.get("hand_min") or {}).items()}
    dmin = {int(k): int(v) for k, v in (route.get("deck_min") or {}).items()}
    for c, n in hmin.items():
        if h.get(c, 0) < n:
            return False
    for c, n in dmin.items():
        if c == drop_dmin_card:
            continue
        if deck.get(c, 0) - h.get(c, 0) < n:
            return False
    gen = route.get("generic") or ()
    if gen:
        avail = {c: n - hmin.get(c, 0) for c, n in h.items()
                 if n - hmin.get(c, 0) > 0}
        if not probability._match_generic(gen, avail):
            return False
    return True


def _shortage_metrics(deck, routes, card):
    states = list(probability.enumerate_hand_states(deck, sorted(deck)))
    dc = deck.get(card, 0)
    naive = 0
    otherwise = 0
    needs = {}
    for r in routes:
        need = int((r.get("deck_min") or {}).get(card, 0))
        if need > 0:
            needs.setdefault(need, []).append(r)
    for h, w in states:
        hc = h.get(card, 0)
        if hc <= 0:
            continue
        hit = hit2 = False
        for need, rs in needs.items():
            if hc > dc - need:
                hit = True
                for r in rs:
                    if _feasible(r, h, deck, drop_dmin_card=card):
                        hit2 = True
                        break
            if hit2:
                break
        if hit:
            naive += w
        if hit2:
            otherwise += w
    return {"reported": 0.0, "naive_hand_exceeds_limit_percent": round(100.0 * naive / DENOM, 6),
            "otherwise_feasible_shortage_percent": round(100.0 * otherwise / DENOM, 6),
            "routes_needing_card": {str(k): len(v) for k, v in needs.items()}}


def _synthetic():
    deck = {1: 3, 9: 37}
    route = {"hand_min": {}, "deck_min": {1: 2}, "generic": []}
    res = counterfactual.study(deck, [route], cards=[1])
    states = list(probability.enumerate_hand_states(deck, sorted(deck)))
    naive = sum(w for h, w in states if h.get(1, 0) >= 2)
    return {
        "deck": {str(k): v for k, v in deck.items()},
        "route": route,
        "reported_search_target_shortage_prob": res["cards"]["1"]["search_target_shortage_prob"],
        "duplicate_draw_prob": res["cards"]["1"]["duplicate_draw_prob"],
        "expected_shortage_percent_otherwise_feasible": round(100.0 * naive / DENOM, 6),
        "explanation": "For h_A>=2 remaining deck has <2 copies, so route is "
                       "infeasible (bits=0); code requires bits=1 simultaneously, "
                       "making result identically zero.",
    }


def run_counterfactual():
    decks = load_decks()
    prog = decks["program"]
    rb, _spec, _facts = library.routes_from_matrix()
    routes = rb["full"]
    stored = load_json("counterfactual/counterfactual.json")
    cards = [int(x) for x in stored["studied_cards"]]
    actual_shortage = {str(c): _shortage_metrics(prog, routes, c) for c in cards}
    # Degeneracy of fixed_route_failure_but_alternative / unreachable_interval.
    alt_rows = {}
    interval_rows = {}
    for c in cards:
        rec = stored["cards"][str(c)]
        alt_rows[str(c)] = {
            "hand_route_count": rec["hand_route_count"],
            "natural_draw_prob": rec["natural_draw_prob"],
            "coverage_with_card_in_hand": rec["coverage_with_card_in_hand"],
            "reported_fixed_route_failure_but_alternative_prob":
                rec["fixed_route_failure_but_alternative_prob"],
            "product_draw_times_coverage": round(
                rec["natural_draw_prob"] * rec["coverage_with_card_in_hand"], 8),
            "replan_recovery_equals_alt":
                rec["replan_recovery_prob"] == rec["fixed_route_failure_but_alternative_prob"],
        }
        interval_rows[str(c)] = rec["unreachable_interval"]
    # Recompute stored card metrics independently (spot check all 8).
    metrics_check = {}
    states = list(probability.enumerate_hand_states(prog, sorted(prog)))
    masks = []
    for h, w in states:
        bits = 0
        for i, r in enumerate(routes):
            if _feasible(r, h, prog):
                bits |= 1 << i
        masks.append((h, w, bits))
    for c in cards:
        rec = stored["cards"][str(c)]
        hand_idx = [i for i, r in enumerate(routes)
                    if c in probability.route_hand_min(r)]
        draw = sum(w for h, w, _b in masks if h.get(c, 0) >= 1)
        dead = sum(w for h, w, b in masks if h.get(c, 0) > 0 and not b)
        alt = 0
        for h, w, b in masks:
            if h.get(c, 0) <= 0:
                continue
            spec = any((b >> i) & 1 for i in hand_idx)
            others = any((b >> i) & 1 and i not in hand_idx for i in range(len(routes)))
            if not spec and others:
                alt += w
        metrics_check[str(c)] = {
            "natural_draw_matches": round(draw / DENOM, 8) == rec["natural_draw_prob"],
            "dead_with_card_matches": round(dead / DENOM, 8) == rec["dead_with_card_prob"],
            "alt_recovery_matches": round(alt / DENOM, 8) == rec["fixed_route_failure_but_alternative_prob"],
        }
    return {
        "search_target_shortage_prob": {
            "code_location": "experiments/circular_v2/r9/counterfactual.py:101-111",
            "bug": "condition h.get(card,0) > dc-need and (bits >> idx)&1 is "
                   "algebraically impossible because route_feasible requires "
                   "deck.get(card,0) - hand.get(card,0) >= need.",
            "synthetic_demo": _synthetic(),
            "program_cards": actual_shortage,
            "note_routes_index": "routes.index(r) also aliases equal dicts; "
                                 "use enumerate index.",
        },
        "unreachable_interval_bug": {
            "code_location": "counterfactual.py:161-165",
            "finding": "upper=(draw-feasible_with_card)/DENOM equals dead_with_card/DENOM exactly; interval always [x,x].",
            "stored_intervals": interval_rows,
        },
        "fixed_route_failure_alternative_bug": {
            "code_location": "counterfactual.py:91-99,155-157",
            "finding": "when hand_route_count==0, specific is always False, so "
                       "alt_recovery equals all feasible hands containing card "
                       "(draw*coverage_with_card_in_hand); not a fixed-route failure.",
            "cards": alt_rows,
        },
        "hardcoded_denominator_40": denom_bug(),
        "optimizer_coverage_key_cache_bug": cache_bug(),
        "stored_card_metric_reproduction": metrics_check,
        "probability_bruteforce_check": bruteforce_check(),
        "other_notes": [
            "counterfactual.py:132 unknown flag in constraints.py:132 is "
            "`bool(runtime) and not generic and False` (always False); no "
            "current verified route has runtime_required, so no numeric impact.",
            "counterfactual.py:_route_meta independent_start uses set(hmin)=={card} "
            "ignoring required copy count; minor.",
        ],
    }
