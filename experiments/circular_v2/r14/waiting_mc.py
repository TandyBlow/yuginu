"""Fixed-seed Monte Carlo estimators for T_G and R_H."""
import math
import random
import time

from .common import wilson_ci
from .hand_combos import clean_deck, physical_deck
from .model_waiting import _hand_with, _rem_with


def waiting_mc(feasible_fn, initial_hand, remaining_deck, *, samples=4000,
               seed=0, H_values=(0, 1, 2, 3, 4, 5, 8, 10),
               exact_report=None):
    t0 = time.perf_counter()
    deck = clean_deck(remaining_deck)
    types = sorted(deck)
    counts = [deck[t] for t in types]
    N = sum(counts)
    physical = physical_deck(deck)
    rng = random.Random(seed)
    H_values = sorted(set(int(h) for h in H_values))
    max_k = N
    hit_counts = [0] * (N + 1)
    never = 0
    unknown_ever = 0
    immediate_counts = {k: {"reachable": 0, "unreachable": 0, "unknown": 0}
                        for k in range(N + 1)}
    r_values = {str(H): [] for H in H_values}
    for _ in range(int(samples)):
        seq = list(physical)
        rng.shuffle(seq)
        hand = dict(initial_hand)
        rem = dict(deck)
        first = None
        for k in range(N + 1):
            status = feasible_fn(hand, rem)
            if status not in immediate_counts[k]:
                status = "unknown"
            immediate_counts[k][status] += 1
            if first is None:
                if status == "reachable":
                    first = k
                    hit_counts[k] += 1
                elif status == "unknown":
                    unknown_ever += 1
            if k == N:
                break
            card = seq[k]
            hand[card] = hand.get(card, 0) + 1
            rem[card] -= 1
            if rem[card] == 0:
                del rem[card]
        if first is None:
            never += 1
        for H in H_values:
            val = first if first is not None and first <= H else H
            r_values[str(H)].append(val)
    n = int(samples)
    hit_prob = {str(k): round(hit_counts[k] / n, 10) for k in range(N + 1)}
    imm = {}
    for k in range(N + 1):
        imm[str(k)] = {s: round(immediate_counts[k][s] / n, 10)
                       for s in immediate_counts[k]}
    p_inf = never / n
    r_summary = {}
    for H in H_values:
        vals = r_values[str(H)]
        mean = sum(vals) / n
        var = sum((v - mean) ** 2 for v in vals) / max(1, n - 1)
        se = math.sqrt(var / n) if n else 0.0
        entry = {
            "H": H, "mean": round(mean, 8),
            "ci95": [round(mean - 1.96 * se, 8),
                     round(mean + 1.96 * se, 8)],
            "se": round(se, 8),
        }
        if exact_report and str(H) in exact_report.get("H_sensitivity", {}):
            ex = exact_report["H_sensitivity"][str(H)]["R_H"]
            entry["exact"] = ex
            entry["abs_error"] = round(abs(mean - ex), 8)
        r_summary[str(H)] = entry
    return {
        "method": "mc_random_permutations", "samples": n, "seed": int(seed),
        "N": N, "first_hit_probability": hit_prob,
        "P_T_infinity": round(p_inf, 10),
        "P_T_infinity_wilson_ci": wilson_ci(never, n),
        "unknown_first_hit_samples": unknown_ever,
        "unknown_probability": round(unknown_ever / n, 10),
        "immediate_reachability_by_k": imm,
        "R_H": r_summary,
        "elapsed_sec": round(time.perf_counter() - t0, 4),
    }
