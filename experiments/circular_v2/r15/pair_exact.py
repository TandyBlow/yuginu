"""Exact exhaustive paired comparison on tiny slot decks (marginal validation)."""
import math
import time
from collections import Counter
from math import comb

from . import common
from .pair_coupling import all_permutations, diff_slots, physical_cards
from .pair_sim import run_paired_with_perms
from .ref_solver import evaluate_opening


def _marginal(counts):
    tot = sum(counts.values())
    return {str(k): round(counts.get(k, 0) / tot, 10) for k in (0, 1, 2, 3)}


def _opening_hand_check(cards, hand_size):
    n = len(cards)
    den_hyper = comb(n, hand_size)
    n_perm = math.factorial(n)
    hc = Counter()
    for perm in all_permutations(n):
        hc[tuple(sorted(cards[i] for i in perm[:hand_size]))] += 1
    total = 0
    max_err = 0.0
    for hand, cnt in hc.items():
        ways = 1
        tmp = Counter(cards)
        for name, k in Counter(hand).items():
            ways *= comb(tmp[name], k)
            tmp[name] -= k
        p_enum = cnt / n_perm
        p_exact = ways / den_hyper
        max_err = max(max_err, abs(p_enum - p_exact))
        total += cnt
    return {"max_abs_error": round(max_err, 12),
            "all_perms": total == n_perm}


def run_exact_pair(name, deck0, deck1, opp_deck, remove_card, add_card,
                   *, hand_size=2, hand1_size=None, horizon=2, lp=2000,
                   self_policy="greedy", opp_policy="greedy", max_trials=20000):
    t0 = time.perf_counter()
    sl = diff_slots(deck0, remove_card, add_card)
    cards0, cards1 = sl["cards0"], sl["cards1"]
    clean1 = Counter({k: v for k, v in Counter(deck1).items() if v > 0})
    if Counter(cards1) != clean1:
        raise ValueError("deck1 is not deck0 - remove + add")
    opp_cards = physical_cards(opp_deck)
    n0, n1 = len(cards0), len(opp_cards)
    n_trials = math.factorial(n0) * math.factorial(n1)
    if n_trials > max_trials:
        raise ValueError("too many permutations: %d" % n_trials)
    cfg = dict(hand_size=hand_size, hand1_size=hand1_size, horizon=horizon,
               lp=lp, self_policy=self_policy, opp_policy=opp_policy)
    memo = {}
    cnt0, cnt1 = Counter(), Counter()
    pair = Counter()
    merged = 0
    merged_mismatch = 0
    rng_calls = 0
    for p0 in all_permutations(n0):
        for p1 in all_permutations(n1):
            r = run_paired_with_perms(cards0, cards1, opp_cards, list(p0),
                                      list(p1), "exact", dp_memo=memo, **cfg)
            o0, o1 = r["outcome0"], r["outcome1"]
            cnt0[o0] += 1
            cnt1[o1] += 1
            pair[(o0, o1)] += 1
            merged += int(r["merged"])
            merged_mismatch += int(r["merged"] and
                                   r["outcome0"] != r["outcome1"])
            rng_calls += r["rng_calls"]
    n = n_trials
    ex0 = evaluate_opening(deck0, opp_deck, hand_size=hand_size,
                           hand1_size=hand1_size, horizon=horizon, lp=lp,
                           self_policy=self_policy, opp_policy=opp_policy)
    ex1 = evaluate_opening(deck1, opp_deck, hand_size=hand_size,
                           hand1_size=hand1_size, horizon=horizon, lp=lp,
                           self_policy=self_policy, opp_policy=opp_policy)
    m0, m1 = _marginal(cnt0), _marginal(cnt1)
    e0 = {"0": ex0["p_self_win"], "1": ex0["p_opp_win"],
          "2": ex0["p_draw"], "3": ex0["p_unresolved"]}
    e1 = {"0": ex1["p_self_win"], "1": ex1["p_opp_win"],
          "2": ex1["p_draw"], "3": ex1["p_unresolved"]}
    err0 = max(abs(m0[k] - e0[k]) for k in e0)
    err1 = max(abs(m1[k] - e1[k]) for k in e1)
    w0 = sum(c for (a, _b), c in pair.items() if a == 0) / n
    w1 = sum(c for (_a, b), c in pair.items() if b == 0) / n
    n01 = sum(c for (a, b), c in pair.items() if a != 0 and b == 0)
    n10 = sum(c for (a, b), c in pair.items() if a == 0 and b != 0)
    n11 = sum(c for (a, b), c in pair.items() if a == 0 and b == 0)
    n00 = sum(c for (a, b), c in pair.items() if a != 0 and b != 0)
    var0 = w0 * (1 - w0)
    var1 = w1 * (1 - w1)
    d2 = sum(c for (a, b), c in pair.items() if (a == 0) != (b == 0)) / n
    var_paired = d2 - (w1 - w0) ** 2
    out = {
        "name": name, "n_trials": n_trials,
        "slot_layout": {"n0": n0, "n_opp": n1, "swap_slot": sl["swap_slot"],
                        "remove_card": remove_card, "add_card": add_card,
                        "cards0": cards0, "cards1": cards1,
                        "opp_cards": opp_cards},
        "config": cfg,
        "marginal_deck0": m0, "marginal_deck1": m1,
        "exact_dp_deck0": e0, "exact_dp_deck1": e1,
        "marginal_max_abs_error": round(max(err0, err1), 12),
        "marginals_match_exact": max(err0, err1) < 1e-9,
        "transition_matrix": {"%d,%d" % k: v for k, v in sorted(pair.items())},
        "paired_counts": {"both_win_n11": n11, "deck0_win_only_n10": n10,
                          "deck1_win_only_n01": n01, "both_nonwin_n00": n00},
        "exact_delta_transition": round((n01 - n10) / n, 10),
        "exact_delta_winprob": round(w1 - w0, 10),
        "paired_variance": round(var_paired, 8),
        "independent_variance": round(var0 + var1, 8),
        "variance_ratio_indep_over_paired": round(
            (var0 + var1) / var_paired, 4) if var_paired > 0 else None,
        "merged_trials": merged,
        "merged_fraction": round(merged / n, 6),
        "merged_outcome_equal": merged_mismatch == 0,
        "rng_calls": rng_calls,
        "opening_hand_check_deck0":
            _opening_hand_check(cards0, hand_size),
        "opening_hand_check_deck1":
            _opening_hand_check(cards1, hand_size),
        "elapsed_sec": round(time.perf_counter() - t0, 3),
    }
    out["all_checks_ok"] = (out["marginals_match_exact"] and
                            abs(out["exact_delta_transition"] -
                                out["exact_delta_winprob"]) < 1e-9 and
                            out["opening_hand_check_deck0"]["max_abs_error"] < 1e-12 and
                            out["opening_hand_check_deck1"]["max_abs_error"] < 1e-12)
    return out


def run(out_dir=None, verbose=True):
    out_dir = common.ensure_dir(out_dir or common.OUT_DIR)
    deck0 = {"burn2": 1, "res": 2, "starter": 1, "big": 1}
    deck1 = {"burn2": 1, "res": 2, "big": 1, "draw2": 1}
    opp = {"res": 1, "neg": 1, "big": 1}
    res = run_exact_pair("exact_paired_tiny", deck0, deck1, opp,
                         "starter", "draw2")
    common.write_json(out_dir / "paired_exact.json", res)
    if verbose:
        print("exact paired:", res["marginals_match_exact"],
              res["exact_delta_winprob"], "var ratio",
              res["variance_ratio_indep_over_paired"], "merged",
              res["merged_trials"], "elapsed", res["elapsed_sec"])
    return res
