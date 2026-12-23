"""Monte Carlo paired comparison: slot coupling vs naive vs independent."""
import math
import time
from collections import Counter

from . import common
from .pair_coupling import diff_slots, physical_cards, slot_permutation
from .pair_sim import run_paired_trial, simulate_with_perms
from .ref_solver import evaluate_opening


def _var(xs):
    n = len(xs)
    if n < 2:
        return 0.0
    m = sum(xs) / n
    return sum((x - m) ** 2 for x in xs) / (n - 1)


def _corr(xs, ys):
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    num = sum((a - mx) * (b - my) for a, b in zip(xs, ys))
    dx = sum((a - mx) ** 2 for a in xs) ** 0.5
    dy = sum((b - my) ** 2 for b in ys) ** 0.5
    return num / (dx * dy) if dx and dy else 0.0


def _summarize(trials):
    n = len(trials)
    w0 = [t["w0"] for t in trials]
    w1 = [t["w1"] for t in trials]
    d = [b - a for a, b in zip(w0, w1)]
    c0 = Counter(t["outcome0"] for t in trials)
    c1 = Counter(t["outcome1"] for t in trials)
    n01 = sum(1 for a, b in zip(w0, w1) if a == 0 and b == 1)
    n10 = sum(1 for a, b in zip(w0, w1) if a == 1 and b == 0)
    w0m, w1m, dm = sum(w0) / n, sum(w1) / n, sum(d) / n
    vd = _var(d)
    half = 1.96 * math.sqrt(vd / n) if vd > 0 else 0.0
    v0, v1 = _var(w0), _var(w1)
    merged = sum(1 for t in trials if t["merged"])
    mismatch = sum(1 for t in trials if t["merged"] and
                   t["outcome0"] != t["outcome1"])
    return {
        "n": n,
        "w0": round(w0m, 8), "w1": round(w1m, 8),
        "w0_wilson": common.wilson_ci(sum(w0), n),
        "w1_wilson": common.wilson_ci(sum(w1), n),
        "marginal0": {str(k): round(v / n, 8) for k, v in c0.items()},
        "marginal1": {str(k): round(v / n, 8) for k, v in c1.items()},
        "delta_winprob": round(dm, 8),
        "delta_ci95": [round(dm - half, 8), round(dm + half, 8)],
        "delta_transition": round((n01 - n10) / n, 8),
        "counts": {"n11": sum(1 for a, b in zip(w0, w1) if a and b),
                   "n00": sum(1 for a, b in zip(w0, w1) if not a and not b),
                   "n10": n10, "n01": n01},
        "var_paired_diff": round(vd, 8),
        "var_indep_sum": round(v0 + v1, 8),
        "variance_ratio": round((v0 + v1) / vd, 4) if vd > 0 else None,
        "corr_w0_w1": round(_corr(w0, w1), 5),
        "merged": merged, "merged_fraction": round(merged / n, 5),
        "merged_outcome_mismatch": mismatch,
    }


def _independent_trials(cards0, cards1, opp_cards, seeds, cfg):
    out = []
    for i, s in enumerate(seeds):
        n0, n1 = len(cards0), len(opp_cards)
        r0 = simulate_with_perms(cards0, opp_cards,
                                 slot_permutation("%s:a" % s, n0, 0),
                                 slot_permutation("%s:a" % s, n1, 1),
                                 s, **cfg)
        r1 = simulate_with_perms(cards1, opp_cards,
                                 slot_permutation("%s:b" % s, n0, 0),
                                 slot_permutation("%s:b" % s, n1, 1),
                                 s, **cfg)
        out.append({"outcome0": r0["outcome"], "outcome1": r1["outcome"],
                    "w0": int(r0["outcome"] == 0),
                    "w1": int(r1["outcome"] == 0), "merged": False})
    return out


def run_mc(name, deck0, deck1, remove_card, add_card, opp_deck, *,
           hand_size=2, hand1_size=None, horizon=2, lp=2000,
           self_policy="greedy", opp_policy="greedy",
           n_samples=3000, seed0=0):
    t0 = time.perf_counter()
    sl = diff_slots(deck0, remove_card, add_card)
    cards0, cards1 = sl["cards0"], sl["cards1"]
    naive0, naive1 = physical_cards(deck0), physical_cards(deck1)
    opp_cards = physical_cards(opp_deck)
    cfg = dict(hand_size=hand_size, hand1_size=hand1_size, horizon=horizon,
               lp=lp, self_policy=self_policy, opp_policy=opp_policy)
    seeds = list(range(seed0, seed0 + n_samples))
    memo = {}
    paired = [run_paired_trial(cards0, cards1, opp_cards, s,
                               dp_memo=memo, **cfg) for s in seeds]
    naive = [run_paired_trial(naive0, naive1, opp_cards, s,
                              dp_memo=memo, **cfg) for s in seeds]
    indep = _independent_trials(cards0, cards1, opp_cards, seeds, cfg)
    ex0 = evaluate_opening(deck0, opp_deck, hand_size=hand_size,
                           hand1_size=hand1_size, horizon=horizon, lp=lp,
                           self_policy=self_policy, opp_policy=opp_policy)
    ex1 = evaluate_opening(deck1, opp_deck, hand_size=hand_size,
                           hand1_size=hand1_size, horizon=horizon, lp=lp,
                           self_policy=self_policy, opp_policy=opp_policy)
    s_pair, s_naive, s_indep = (_summarize(paired), _summarize(naive),
                                _summarize(indep))
    exact_delta = ex1["p_self_win"] - ex0["p_self_win"]

    def _cover(db, ex):
        ci = db["w0_wilson"]
        ok0 = ci[0] is None or ci[0] <= ex["p_self_win"] <= ci[1]
        ci1 = db["w1_wilson"]
        ok1 = ci1[0] is None or ci1[0] <= ex1["p_self_win"] <= ci1[1]
        return ok0 and ok1

    out = {
        "name": name, "config": cfg, "n_samples": n_samples,
        "remove_card": remove_card, "add_card": add_card,
        "opponent_deck": opp_deck,
        "slot_cards0": cards0, "slot_cards1": cards1,
        "exact_dp_deck0": ex0, "exact_dp_deck1": ex1,
        "exact_delta": round(exact_delta, 8),
        "paired": s_pair, "naive": s_naive, "independent": s_indep,
        "paired_marginals_cover_exact": _cover(s_pair, ex0),
        "naive_marginals_cover_exact": _cover(s_naive, ex0),
        "exact_delta_in_paired_ci": (s_pair["delta_ci95"][0] <= exact_delta
                                     <= s_pair["delta_ci95"][1]),
        "elapsed_sec": round(time.perf_counter() - t0, 3),
    }
    return out


def run(out_dir=None, verbose=True):
    out_dir = common.ensure_dir(out_dir or common.OUT_DIR)
    deck0 = {"ss_res": 1, "res": 2, "starter": 1, "big": 1, "blank": 1}
    deck1 = {"ss_res": 1, "res": 2, "draw2": 1, "big": 1, "blank": 1}
    opp = {"res": 1, "big": 1, "neg": 1, "blank": 1}
    res = run_mc("mc_multicopy_search", deck0, deck1, "starter", "draw2",
                 opp, hand_size=2, horizon=2, lp=2000,
                 n_samples=3000)
    common.write_json(out_dir / "paired_mc.json", res)
    if verbose:
        for k in ("paired", "naive", "independent"):
            s = res[k]
            print(k, "delta", s["delta_winprob"], "var", s["var_paired_diff"],
                  "ratio", s["variance_ratio"], "corr", s["corr_w0_w1"],
                  "merged", s["merged"])
        print("exact delta", res["exact_delta"],
              "paired covers", res["paired_marginals_cover_exact"],
              "elapsed", res["elapsed_sec"])
    return res
