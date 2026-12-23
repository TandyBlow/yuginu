"""Deck-level metrics, rank statistics and counterexample detection."""
import time
from math import comb

from . import common
from .duel_analysis import (_write_csv, _write_plot, find_counterexamples,
                            pairwise_agreement)
from .duel_actions import legal_decisions
from .duel_decks import (CANDIDATE_DECKS, OPPONENT_DECK, REFERENCE_DECK)
from .duel_solver import evaluate_opening
from .duel_state import make_state, opening_states
from .duel_tactic import (DuoOracle, duel_tactic_base, min_hand,
                           reach_fraction, waiting)
from .hand_combos import enumerate_hand_multisets
from .model_equiv import equivalent_hand_count

GOAL_BOARD = {"field_has": {"big": 1}}


def _f_curve(oracle, deck, max_h=6):
    n = sum(deck.values())
    out = []
    for h in range(0, min(max_h, n) + 1):
        res = reach_fraction(oracle, deck, h)
        out.append({"h": h, "probability": res["probability"],
                    "fraction": res})
    return out


def _legal_action_count(deck):
    n = sum(deck.values())
    total, wsum = 0.0, 0.0
    for hand, rem, w in enumerate_hand_multisets(deck, 3):
        st = make_state(deck, {}, hand0=hand, hand1={}, horizon=4)
        cnt = len(legal_decisions(st))
        total += cnt * w
        wsum += w
    return round(total / wsum, 6) if wsum else 0.0


def tactical_metrics(deck, ref_curve, *, max_oracle_nodes=8000):
    t0 = time.perf_counter()
    oracle = DuoOracle(duel_tactic_base(), GOAL_BOARD,
                       max_nodes=max_oracle_nodes, time_limit=8.0)
    kres = min_hand(oracle, deck, max_h=5)
    curve = _f_curve(oracle, deck, 6)
    f_open = next((r["probability"] for r in curve if r["h"] == 3), 0.0)
    eq = equivalent_hand_count(ref_curve, f_open,
                               deck_size=sum(deck.values()))
    wt = waiting(oracle, {}, deck, H_values=(0, 1, 2, 3, 4, 5, 6))
    return {
        "K": kres.get("k"), "K_status": kres.get("status"),
        "K_witness": kres.get("witness_hands", [])[:2],
        "F_curve": curve, "F_hand3": f_open,
        "equivalent_hand_on_reference": eq,
        "equiv_hand_needed": eq.get("equivalent_h") if eq.get("invertible") else None,
        "R_H": {h: wt["H_sensitivity"][h]["R_H"] for h in wt["H_sensitivity"]},
        "P_T_infinity": wt["P_T_infinity"],
        "wait_non_monotone": wt.get("non_monotone_immediate"),
        "legal_action_count": _legal_action_count(deck),
        "oracle_calls": oracle.calls,
        "elapsed_sec": round(time.perf_counter() - t0, 4),
    }


def true_metrics(deck, opp_deck=OPPONENT_DECK, *, hand_size=3, horizon=4):
    out = {}
    configs = [
        ("true_win_vs_random", "greedy", "random"),
        ("true_win_vs_adversarial", "greedy", "adversarial"),
        ("true_win_public_minimax", "adversarial", "adversarial"),
    ]
    t0 = time.perf_counter()
    for key, rs, ro in configs:
        out[key] = evaluate_opening(
            deck, opp_deck, hand_size=hand_size, horizon=horizon,
            rule_self=rs, rule_opp=ro)
    out["true_elapsed_sec"] = round(time.perf_counter() - t0, 4)
    return out


def reference_curve():
    oracle = DuoOracle(duel_tactic_base(), GOAL_BOARD)
    return _f_curve(oracle, REFERENCE_DECK, 6)


def run_suite(out_dir=None, decks=None, verbose=True):
    out_dir = common.ensure_dir(out_dir or common.OUT_DIR)
    decks = decks or CANDIDATE_DECKS
    timer = common.Timer()
    ref = reference_curve()
    ref_pts = [(r["h"], r["probability"]) for r in ref]
    results = {}
    for name, deck in decks.items():
        tac = tactical_metrics(deck, ref_pts)
        true = true_metrics(deck)
        results[name] = {"deck": deck, "tactical": tac, "true": true}
        if verbose:
            print("  %s: K=%s F3=%.4f R4=%.3f CA=%.3f win_rand=%.3f win_adv=%.3f" % (
                name, tac["K"], tac["F_hand3"], tac["R_H"]["4"],
                true["true_win_vs_random"]["expected_terminal_visible_ca"],
                true["true_win_vs_random"]["p_self_win"],
                true["true_win_vs_adversarial"]["p_self_win"]))
    out = {
        "schema": "r14_duel_suite_v1",
        "reference_curve": ref_pts,
        "opponent_deck": OPPONENT_DECK,
        "goal_board": GOAL_BOARD,
        "results": results,
        "analysis": analyze(results),
        "run": timer.stats(),
    }
    common.write_json(out_dir / "duel_suite.json", out)
    _write_csv(out_dir / "duel_suite.csv", results)
    _write_plot(out_dir, ref_pts, results)
    return out


def analyze(results):
    from .duel_analysis import spearman as _sp
    metrics = {
        "F_hand3": lambda r, cfg: r["tactical"]["F_hand3"],
        "K_lower_better": lambda r, cfg: (
            -float(r["tactical"]["K"])
            if r["tactical"]["K"] is not None else None),
        "equiv_hand_lower_better": lambda r, cfg: (
            -r["tactical"]["equiv_hand_needed"]
            if r["tactical"]["equiv_hand_needed"] is not None else None),
        "R_H4_lower_better": lambda r, cfg: -r["tactical"]["R_H"]["4"],
        "legal_actions": lambda r, cfg: r["tactical"]["legal_action_count"],
    }
    targets = {
        "true_win_vs_random": lambda r: r["true"]["true_win_vs_random"]["p_self_win"],
        "true_win_vs_adversarial": lambda r: r["true"]["true_win_vs_adversarial"]["p_self_win"],
        "true_win_public_minimax": lambda r: r["true"]["true_win_public_minimax"]["p_self_win"],
    }
    names = sorted(results)
    ranking = {}
    for tname, tf in targets.items():
        tv = {n: tf(results[n]) for n in names}
        mset = dict(metrics)
        mset["visible_ca_matched_config"] = lambda r, cfg: r["true"][cfg][
            "expected_terminal_visible_ca"]
        ranking[tname] = {}
        for mname, mf in mset.items():
            mv = {n: mf(results[n], tname) for n in names
                  if mf(results[n], tname) is not None}
            common_names = sorted(set(mv) & set(tv))
            sp = _sp([mv[n] for n in common_names],
                     [tv[n] for n in common_names])
            kd, inv, ties, pairs = pairwise_agreement(
                mv, tv, common_names, tol=1e-9)
            ranking[tname][mname] = {
                "spearman": round(sp, 6) if sp is not None else None,
                "pairs_compared": pairs, "pairs_opposite": inv,
                "misjudgment_rate": round(inv / pairs, 6) if pairs else None,
                "metric_tie_pairs": ties,
                "n_decks": len(common_names),
            }
    counterexamples = find_counterexamples(results, names)
    return {"ranking": ranking, "counterexamples": counterexamples}




if __name__ == "__main__":
    import json as _json
    _res = run_suite(verbose=True)
    print(_json.dumps({"decks": len(_res["results"]),
                       "elapsed": _res["run"]}, ensure_ascii=False))
