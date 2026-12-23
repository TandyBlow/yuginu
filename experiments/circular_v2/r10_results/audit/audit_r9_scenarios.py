"""Audit R9 scenarios.py discard semantics and recompute random/adversarial."""
import math
from collections import Counter

from experiments.circular_v2.r9 import library, probability

from audit_r9_common import load_decks, load_json
from audit_r9_scenario_eval import (any_ok, discard_outcomes, hand_loss_modes,
                                    norm_routes, subhand)

STARTERS = [13597785, 59581480, 56651978, 64491754, 97556336,
            70488851, 25661743]


def _known_answers():
    route = norm_routes([{"hand_min": {1: 1}, "deck_min": {}, "generic": []}])
    route2 = norm_routes([{"hand_min": {1: 1, 2: 1}, "deck_min": {},
                            "generic": []}])
    route_need2 = norm_routes([{"hand_min": {1: 2}, "deck_min": {},
                                 "generic": []}])

    def case(name, hand, routes, rem=None):
        h = Counter(hand)
        rem = Counter(rem or {})
        out = {"hand": {str(k): v for k, v in hand.items()}, "modes": {}}
        for k in (1, 2):
            a, rn, rt, adv = hand_loss_modes(h, routes, rem, k)
            out["modes"][str(k)] = {
                "active": a, "random": round(rn / rt, 6),
                "random_fraction": f"{rn}/{rt}", "adversarial": adv,
            }
        return name, out

    tests = dict([
        case("1_starter_A_plus_4_dead__route_A1", {1: 1, 9: 4}, route),
        case("2_copies_A_plus_3_dead__route_A1", {1: 2, 9: 3}, route),
        case("2_distinct_required_AB_plus_3_dead", {1: 1, 2: 1, 9: 3}, route2),
        case("2_copies_A_plus_3_dead__route_A2", {1: 2, 9: 3}, route_need2),
    ])
    tests["expected_task_checks"] = {
        "1A4D_route_A1": {"active1": 1.0, "random1": 0.8, "adversarial1": 0.0,
                          "random2": 0.6, "adversarial2": 0.0},
        "2A3D_route_A1": {"active1": 1.0, "random1": 1.0,
                          "adversarial1_exact": 1.0,
                          "note": "adversarial1 is 1.0, not 0.0: removing one "
                                  "copy leaves another copy satisfying A:1; "
                                  "adversarial2=0 (remove both copies).",
                          "random2": 0.9, "adversarial2": 0.0},
        "clarification_2_distinct_required_AB": {
            "random1": 0.6, "adversarial1": 0.0,
            "random2": 0.3, "adversarial2": 0.0},
        "clarification_route_requires_A2": {
            "random1": 0.6, "adversarial1": 0.0,
            "random2": 0.3, "adversarial2": 0.0},
    }
    return tests


def _evaluate_deck(deck, routes, starters=STARTERS):
    states = list(probability.enumerate_hand_states(deck, sorted(deck)))
    rn = norm_routes(routes)
    denom = math.comb(sum(deck.values()), 5)
    assert sum(w for _, w in states) == denom
    s0 = 0
    active = {1: 0, 2: 0}
    random_num = {1: 0, 2: 0}
    adversarial = {1: 0, 2: 0}
    strip = {c: 0 for c in starters}
    strip_cov = {c: 0 for c in starters}
    for hand, w in states:
        rem = Counter(deck)
        rem.subtract(hand)
        rem = Counter({c: n for c, n in rem.items() if n > 0})
        if any_ok(rn, hand, rem):
            s0 += w
        for k in (1, 2):
            outs = discard_outcomes(hand, k)
            flags = []
            for discarded, ways in outs:
                sub = subhand(hand, discarded)
                flags.append((any_ok(rn, sub, rem), ways))
            if any(ok for ok, _ in flags):
                active[k] += w
            if all(ok for ok, _ in flags):
                adversarial[k] += w
            random_num[k] += w * sum(ways for ok, ways in flags if ok)
        for c in starters:
            if hand.get(c, 0) <= 0:
                continue
            h = Counter(hand)
            h[c] -= 1
            if h[c] == 0:
                del h[c]
            strip[c] += w
            if any_ok(rn, h, rem):
                strip_cov[c] += w

    def pct(num, den):
        return {"numerator": int(num), "denominator": int(den),
                "percent": round(100.0 * num / den, 6)}

    out = {
        "hand_states": len(states),
        "s0": pct(s0, denom),
        "active": {str(k): pct(active[k], denom) for k in (1, 2)},
        "random": {str(k): pct(random_num[k], denom * math.comb(5, k))
                   for k in (1, 2)},
        "adversarial": {str(k): pct(adversarial[k], denom) for k in (1, 2)},
        "s3_by_card": {str(c): {
            "hands_containing": pct(strip[c], denom),
            "covered_after_strip": pct(strip_cov[c], denom),
            "conditional": round(strip_cov[c] / max(1, strip[c]), 8)}
            for c in sorted(strip)},
    }
    return out


def run_scenarios():
    decks = load_decks()
    rb, _spec, _facts = library.routes_from_matrix()
    routes = rb["full"]
    stored = load_json("scenarios/scenarios.json")
    result = {"known_answer_tests": _known_answers(),
              "code_finding": {
                  "file": "experiments/circular_v2/r9/scenarios.py",
                  "lines": "52-57 (any over _subhands), 77-86 (s1/s2 fields), 8 (DENOM)",
                  "finding": "s1/s2 compute any(exists feasible subhand) and add "
                             "full state weight once; _subhands deduplicates "
                             "count vectors and ignores discard multiplicity. "
                             "This is best-case active choice, not random or "
                             "adversarial discard. DENOM is fixed C(40,5)."},
              "decks": {}}
    for dn in ("program", "original"):
        ev = _evaluate_deck(decks[dn], routes)
        rec = stored["decks"][dn]["scenarios"]
        check = {
            "stored_s0_percent": rec["s0_normal_opening"]["percent"],
            "recomputed_s0_percent": ev["s0"]["percent"],
            "stored_s1_percent": rec["s1_one_random_card_lost"]["percent"],
            "recomputed_active1_percent": ev["active"]["1"]["percent"],
            "stored_s2_percent": rec["s2_two_random_cards_lost"]["percent"],
            "recomputed_active2_percent": ev["active"]["2"]["percent"],
            "s0_matches": rec["s0_normal_opening"]["percent"] == ev["s0"]["percent"],
            "s1_matches_active": rec["s1_one_random_card_lost"]["percent"] == ev["active"]["1"]["percent"],
            "s2_matches_active": rec["s2_two_random_cards_lost"]["percent"] == ev["active"]["2"]["percent"],
            "s3_matches": all(
                abs(rec["s3_named_starter_stripped"]["by_card"][k]["conditional_coverage_after_strip"]
                    - ev["s3_by_card"][k]["conditional"]) < 1e-8
                for k in ev["s3_by_card"]),
        }
        result["decks"][dn] = {
            "recomputed": ev, "recorded_checks": check,
            "retraction": {
                "s1_random_reported_percent": rec["s1_one_random_card_lost"]["percent"],
                "s1_true_random_percent": ev["random"]["1"]["percent"],
                "s1_random_overstatement_pp": round(
                    rec["s1_one_random_card_lost"]["percent"]
                    - ev["random"]["1"]["percent"], 6),
                "s2_random_reported_percent": rec["s2_two_random_cards_lost"]["percent"],
                "s2_true_random_percent": ev["random"]["2"]["percent"],
                "s2_random_overstatement_pp": round(
                    rec["s2_two_random_cards_lost"]["percent"]
                    - ev["random"]["2"]["percent"], 6),
                "s1_adversarial_percent": ev["adversarial"]["1"]["percent"],
                "s2_adversarial_percent": ev["adversarial"]["2"]["percent"],
            },
        }
    result["retractions"] = [
        "ROUND9_REPORT.md §六 and scenarios.json descriptions call s1/s2 "
        "'random discard'; code implements best-case active choice. Retract "
        "program 82.343%/73.793% and original 56.232%/53.891% as random-discard "
        "numbers. Replace with exact random: program 72.031677%/51.774811%; "
        "original 48.504091%/37.467554%. Adversarial: program "
        "38.711991%/5.076686%; original 22.393041%/3.177013%.",
        "s0 and s3 named-starter conditional values reproduce exactly and remain valid.",
    ]
    return result
